"""Schema constraints, eligibility rules, and state-machine tests for Phase 6.1."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.errors import AppError
from app.domains.auth import models as _auth_models  # noqa: F401
from app.domains.logistics.eligibility import evaluate_shared_delivery_eligibility
from app.domains.logistics.models import (
    DeliveryAssignmentStatus,
    DeliveryBatch,
    DeliveryBatchStatus,
    HandlingRequirement,
    ServiceArea,
)
from app.domains.logistics.state_machine import (
    validate_assignment_transition,
    validate_batch_transition,
)
from app.domains.orders.models import OrderStatus


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with TestingSession() as db:
        yield db
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_logistics_tables_registered_on_metadata() -> None:
    expected = {"service_areas", "delivery_batches", "delivery_assignments"}
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_delivery_batch_db_constraints_reject_invalid_window_and_capacity(
    db_session: Session,
) -> None:
    area = ServiceArea(
        slug="belagavi-urban",
        name="Belagavi Urban",
        district="Belagavi",
        state="Karnataka",
        postal_prefixes=["590"],
    )
    db_session.add(area)
    db_session.flush()

    now = datetime.now(UTC)
    # Invalid window (end <= start)
    db_session.add(
        DeliveryBatch(
            service_area_id=area.id,
            batch_code="BATCH-BAD-WIN",
            route_label="North Route",
            window_start_at=now + timedelta(hours=2),
            window_end_at=now + timedelta(hours=1),
            max_weight_kg=Decimal("100.000"),
            max_orders=10,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Over-capacity reserved weight
    area = ServiceArea(
        slug="belagavi-urban-2",
        name="Belagavi Urban",
        district="Belagavi",
        state="Karnataka",
    )
    db_session.add(area)
    db_session.flush()
    db_session.add(
        DeliveryBatch(
            service_area_id=area.id,
            batch_code="BATCH-OVER-WT",
            route_label="South Route",
            window_start_at=now + timedelta(hours=1),
            window_end_at=now + timedelta(hours=4),
            max_weight_kg=Decimal("50.000"),
            reserved_weight_kg=Decimal("60.000"),
            max_orders=5,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_eligibility_engine_enforces_all_six_rules() -> None:
    now = datetime(2026, 12, 4, 8, 0, 0, tzinfo=UTC)
    batch_id = uuid4()
    base_kwargs = {
        "order_status": OrderStatus.CONFIRMED,
        "delivery_address_snapshot": {
            "district": "Belagavi",
            "state": "Karnataka",
            "postal_code": "590001",
        },
        "estimated_weight_kg": Decimal("15.000"),
        "order_handling": HandlingRequirement.AMBIENT,
        "requested_window_start_at": now + timedelta(hours=1),
        "requested_window_end_at": now + timedelta(hours=3),
        "existing_assignment_status": None,
        "existing_batch_id": None,
        "target_batch_id": batch_id,
        "batch_status": DeliveryBatchStatus.PLANNED,
        "batch_window_start_at": now,
        "batch_window_end_at": now + timedelta(hours=4),
        "batch_max_weight_kg": Decimal("50.000"),
        "batch_reserved_weight_kg": Decimal("35.000"),
        "batch_max_orders": 5,
        "batch_assigned_orders_count": 4,
        "batch_handling": HandlingRequirement.AMBIENT,
        "service_area_active": True,
        "service_area_district": "Belagavi",
        "service_area_state": "Karnataka",
        "service_area_postal_prefixes": ["590"],
    }

    # Exact boundary capacity (35 + 15 == 50 kg, 4 + 1 == 5 orders) -> eligible!
    ok = evaluate_shared_delivery_eligibility(**base_kwargs)
    assert ok.is_eligible is True
    assert ok.reasons == []

    # Rule 1: Unconfirmed order rejected
    r1 = evaluate_shared_delivery_eligibility(
        **{**base_kwargs, "order_status": OrderStatus.PENDING_SIMULATED_PAYMENT}
    )
    assert r1.is_eligible is False
    assert any("Order status" in reason for reason in r1.reasons)

    # Rule 2: Wrong district / postal prefix rejected
    r2 = evaluate_shared_delivery_eligibility(
        **{
            **base_kwargs,
            "delivery_address_snapshot": {
                "district": "Dharwad",
                "state": "Karnataka",
                "postal_code": "580001",
            },
        }
    )
    assert r2.is_eligible is False
    assert any("outside service area" in reason for reason in r2.reasons)

    # Rule 3: Non-overlapping delivery window rejected
    r3 = evaluate_shared_delivery_eligibility(
        **{
            **base_kwargs,
            "requested_window_start_at": now + timedelta(hours=5),
            "requested_window_end_at": now + timedelta(hours=7),
        }
    )
    assert r3.is_eligible is False
    assert any("overlap" in reason for reason in r3.reasons)

    # Rule 4: Exceeds weight or max orders rejected
    r4 = evaluate_shared_delivery_eligibility(
        **{
            **base_kwargs,
            "estimated_weight_kg": Decimal("15.001"),
            "batch_assigned_orders_count": 5,
        }
    )
    assert r4.is_eligible is False
    assert any("weight capacity" in reason for reason in r4.reasons)
    assert any("maximum order capacity" in reason for reason in r4.reasons)

    # Rule 5: Chilled order cannot join ambient batch
    r5 = evaluate_shared_delivery_eligibility(
        **{**base_kwargs, "order_handling": HandlingRequirement.CHILLED}
    )
    assert r5.is_eligible is False
    assert any("Handling requirement" in reason for reason in r5.reasons)

    # Rule 6: Dispatched batch & already-assigned order lock rejected
    r6 = evaluate_shared_delivery_eligibility(
        **{
            **base_kwargs,
            "batch_status": DeliveryBatchStatus.DISPATCHED,
            "existing_assignment_status": DeliveryAssignmentStatus.ASSIGNED,
            "existing_batch_id": uuid4(),
        }
    )
    assert r6.is_eligible is False
    assert any("Batch status" in reason for reason in r6.reasons)
    assert any("another batch" in reason for reason in r6.reasons)


def test_logistics_state_machines_reject_invalid_transitions() -> None:
    validate_batch_transition(DeliveryBatchStatus.PLANNED, DeliveryBatchStatus.DISPATCHED)
    validate_batch_transition(DeliveryBatchStatus.DISPATCHED, DeliveryBatchStatus.COMPLETED)
    with pytest.raises(AppError) as batch_exc:
        validate_batch_transition(DeliveryBatchStatus.COMPLETED, DeliveryBatchStatus.PLANNED)
    assert batch_exc.value.status_code == 409

    validate_assignment_transition(
        DeliveryAssignmentStatus.ASSIGNED,
        DeliveryAssignmentStatus.DISPATCHED,
    )
    validate_assignment_transition(
        DeliveryAssignmentStatus.DISPATCHED,
        DeliveryAssignmentStatus.DELIVERED,
    )
    with pytest.raises(AppError) as assign_exc:
        validate_assignment_transition(
            DeliveryAssignmentStatus.DELIVERED,
            DeliveryAssignmentStatus.ASSIGNED,
        )
    assert assign_exc.value.status_code == 409
