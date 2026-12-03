"""Admin shared-delivery batching, eligibility enforcement, RBAC, and tracking tests (Phase 6.2)."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
from app.domains.orders.models import Order, OrderLine, OrderStatus
from app.domains.products.models import Listing, ProduceUnit, Product
from app.main import app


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


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def _make_user(db: Session, email: str, role: UserRole) -> tuple[User, dict[str, str]]:
    user = User(
        email=email,
        password_hash=hash_password("StrongPass123!"),
        role=role.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.id, role=role)
    return user, {"Authorization": f"Bearer {token}"}


def _make_order(
    db: Session,
    *,
    consumer: User,
    farmer: User,
    status: OrderStatus = OrderStatus.CONFIRMED,
    district: str = "Belagavi",
    state: str = "Karnataka",
    postal_code: str = "590001",
) -> Order:
    product = Product(
        slug=f"prod-{uuid4().hex[:8]}",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db.add(product)
    db.flush()

    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title="Fresh Tomato",
        price_minor=4000,
        currency="INR",
        unit=ProduceUnit.KG.value,
        location_label=f"{district}, {state}",
    )
    db.add(listing)
    db.flush()

    order = Order(
        consumer_id=consumer.id,
        idempotency_key=f"idem-{uuid4().hex[:8]}",
        status=status.value,
        currency="INR",
        subtotal_minor=8000,
        total_minor=8000,
        delivery_address_snapshot={
            "label": "Home",
            "line1": "12 Market Rd",
            "city": district,
            "district": district,
            "state": state,
            "postal_code": postal_code,
        },
    )
    db.add(order)
    db.flush()

    db.add(
        OrderLine(
            order_id=order.id,
            listing_id=listing.id,
            farmer_id=farmer.id,
            product_id=product.id,
            listing_title_snapshot=listing.title,
            product_name_snapshot=product.name,
            unit_snapshot=ProduceUnit.KG.value,
            unit_price_minor_snapshot=4000,
            quantity=Decimal("2.000"),
            line_total_minor=8000,
            currency="INR",
        )
    )
    db.commit()
    db.refresh(order)
    return order


def test_non_admins_are_rejected_from_admin_logistics_endpoints(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, c_headers = _make_user(db_session, "c.log@kisanlink.local", UserRole.CONSUMER)
    _, f_headers = _make_user(db_session, "f.log@kisanlink.local", UserRole.FARMER)

    assert api_client.get("/api/v1/admin/logistics/batches").status_code == 401
    assert api_client.get("/api/v1/admin/logistics/batches", headers=c_headers).status_code == 403
    assert api_client.get("/api/v1/admin/logistics/batches", headers=f_headers).status_code == 403


def test_shared_delivery_assignment_incompatibility_unassign_dispatch_and_tracking(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, admin_headers = _make_user(db_session, "a.log@kisanlink.local", UserRole.ADMIN)
    consumer, c_headers = _make_user(db_session, "c2.log@kisanlink.local", UserRole.CONSUMER)
    _, other_c_headers = _make_user(db_session, "c3.log@kisanlink.local", UserRole.CONSUMER)
    farmer, f_headers = _make_user(db_session, "f2.log@kisanlink.local", UserRole.FARMER)

    order_ok = _make_order(db_session, consumer=consumer, farmer=farmer)
    order_wrong_district = _make_order(
        db_session,
        consumer=consumer,
        farmer=farmer,
        district="Dharwad",
        postal_code="580001",
    )
    order_unconfirmed = _make_order(
        db_session,
        consumer=consumer,
        farmer=farmer,
        status=OrderStatus.PENDING_SIMULATED_PAYMENT,
    )

    # Before assignment: confirmed order shows honest 'requested'; unconfirmed shows 'unavailable'
    pre_ok = api_client.get(f"/api/v1/orders/{order_ok.id}/delivery", headers=c_headers)
    assert pre_ok.status_code == 200
    assert pre_ok.json()["status"] == "requested"
    assert pre_ok.json()["batch_code"] is None

    pre_unconf = api_client.get(
        f"/api/v1/orders/{order_unconfirmed.id}/delivery",
        headers=c_headers,
    )
    assert pre_unconf.status_code == 200
    assert pre_unconf.json()["status"] == "unavailable"

    # Unrelated consumer gets 404
    assert (
        api_client.get(
            f"/api/v1/orders/{order_ok.id}/delivery", headers=other_c_headers
        ).status_code
        == 404
    )

    # 1. Admin creates service area + ambient batch (max 20 kg, max 2 orders)
    area_res = api_client.post(
        "/api/v1/admin/logistics/service-areas",
        headers=admin_headers,
        json={
            "slug": "belagavi-core",
            "name": "Belagavi Core",
            "district": "Belagavi",
            "state": "Karnataka",
            "postal_prefixes": ["590"],
        },
    )
    assert area_res.status_code == 201
    area_id = area_res.json()["id"]

    now = datetime.now(UTC)
    batch_res = api_client.post(
        "/api/v1/admin/logistics/batches",
        headers=admin_headers,
        json={
            "service_area_id": area_id,
            "batch_code": "BLG-AM-01",
            "route_label": "Belagavi North Shared Van",
            "window_start_at": (now + timedelta(hours=2)).isoformat(),
            "window_end_at": (now + timedelta(hours=6)).isoformat(),
            "max_weight_kg": "20.000",
            "max_orders": 2,
            "handling_mode": "ambient",
        },
    )
    assert batch_res.status_code == 201
    batch_id = batch_res.json()["id"]

    # 2. Incompatible orders are rejected with clear reasons (409)
    wrong_area_res = api_client.post(
        f"/api/v1/admin/logistics/batches/{batch_id}/assign",
        headers=admin_headers,
        json={
            "order_id": str(order_wrong_district.id),
            "estimated_weight_kg": "5.000",
            "handling_requirement": "ambient",
        },
    )
    assert wrong_area_res.status_code == 409
    assert "outside service area" in wrong_area_res.json()["error"]["message"]

    wrong_handling_res = api_client.post(
        f"/api/v1/admin/logistics/batches/{batch_id}/assign",
        headers=admin_headers,
        json={
            "order_id": str(order_ok.id),
            "estimated_weight_kg": "5.000",
            "handling_requirement": "chilled",
        },
    )
    assert wrong_handling_res.status_code == 409
    assert "Handling requirement" in wrong_handling_res.json()["error"]["message"]

    # 3. Eligible order is assigned -> updates capacity & batch status
    assign_res = api_client.post(
        f"/api/v1/admin/logistics/batches/{batch_id}/assign",
        headers=admin_headers,
        json={
            "order_id": str(order_ok.id),
            "estimated_weight_kg": "12.000",
            "handling_requirement": "ambient",
        },
    )
    assert assign_res.status_code == 200
    a_body = assign_res.json()
    assert a_body["status"] == "assigned"
    assert a_body["assigned_orders_count"] == 1
    assert Decimal(a_body["reserved_weight_kg"]) == Decimal("12.000")
    assignment_id = a_body["assignments"][0]["id"]

    # Unassign restores capacity cleanly, then re-assign and dispatch -> complete
    unassign_res = api_client.post(
        f"/api/v1/admin/logistics/assignments/{assignment_id}/unassign",
        headers=admin_headers,
        json={"reason": "Rebalancing morning van load"},
    )
    assert unassign_res.status_code == 200
    assert unassign_res.json()["status"] == "requested"

    reassign_res = api_client.post(
        f"/api/v1/admin/logistics/batches/{batch_id}/assign",
        headers=admin_headers,
        json={
            "order_id": str(order_ok.id),
            "estimated_weight_kg": "12.000",
            "handling_requirement": "ambient",
        },
    )
    assert reassign_res.status_code == 200

    disp_res = api_client.post(
        f"/api/v1/admin/logistics/batches/{batch_id}/status",
        headers=admin_headers,
        json={"target_status": "dispatched"},
    )
    assert disp_res.status_code == 200
    assert disp_res.json()["status"] == "dispatched"

    # Both consumer and fulfilling farmer see 'dispatched' with batch code & route
    for headers in (c_headers, f_headers):
        track = api_client.get(f"/api/v1/orders/{order_ok.id}/delivery", headers=headers)
        assert track.status_code == 200
        assert track.json()["status"] == "dispatched"
        assert track.json()["batch_code"] == "BLG-AM-01"

    comp_res = api_client.post(
        f"/api/v1/admin/logistics/batches/{batch_id}/status",
        headers=admin_headers,
        json={"target_status": "completed"},
    )
    assert comp_res.status_code == 200
    assert (
        api_client.get(f"/api/v1/orders/{order_ok.id}/delivery", headers=c_headers).json()["status"]
        == "delivered"
    )

    # Audit trail covers area, batch, assign, unassign, and status changes
    actions = set(db_session.scalars(select(AuditEvent.action)).all())
    assert {
        "logistics.service_area.created",
        "logistics.batch.created",
        "logistics.assignment.assigned",
        "logistics.assignment.unassigned",
        "logistics.batch.status_updated",
    }.issubset(actions)
