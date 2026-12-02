from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
from app.domains.products.models import ProduceUnit, Product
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


def _seed_user(db: Session, email: str, role: UserRole) -> tuple[User, dict[str, str]]:
    user = User(
        email=email,
        password_hash=hash_password("ValidPass123!"),
        role=role.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    token = create_access_token(user_id=user.id, role=user.role)
    return user, {"Authorization": f"Bearer {token}"}


def test_admin_moderation_lifecycle_and_consumer_visibility(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, farmer_headers = _seed_user(db_session, "farmer.mod@kisanlink.local", UserRole.FARMER)
    _, consumer_headers = _seed_user(db_session, "consumer.mod@kisanlink.local", UserRole.CONSUMER)
    admin, admin_headers = _seed_user(db_session, "admin.mod@kisanlink.local", UserRole.ADMIN)

    product = Product(
        slug="spinach",
        name="Spinach",
        category="Vegetables",
        default_unit=ProduceUnit.BUNCH.value,
        is_active=True,
    )
    db_session.add(product)
    db_session.commit()

    # Farmer creates listing -> pending_review -> hidden from consumers
    create_res = api_client.post(
        "/api/v1/farmer/listings",
        headers=farmer_headers,
        json={
            "product_id": str(product.id),
            "title": "Fresh Palak Bunches",
            "price_minor": 2000,
            "unit": "bunch",
            "available_quantity": "40.000",
            "location_label": "Belagavi, Karnataka",
        },
    )
    assert create_res.status_code == 201
    listing_id = create_res.json()["id"]
    assert api_client.get("/api/v1/listings").json()["items"] == []

    # Non-admins cannot access admin moderation endpoints
    assert api_client.get("/api/v1/admin/listings", headers=farmer_headers).status_code == 403
    assert api_client.get("/api/v1/admin/listings", headers=consumer_headers).status_code == 403
    assert api_client.get("/api/v1/admin/listings").status_code == 401
    assert (
        api_client.post(
            f"/api/v1/admin/listings/{listing_id}/moderate",
            headers=farmer_headers,
            json={"action": "approve"},
        ).status_code
        == 403
    )

    # Admin sees pending listing in queue
    queue = api_client.get(
        "/api/v1/admin/listings",
        headers=admin_headers,
        params={"moderation_status": "pending_review"},
    )
    assert queue.status_code == 200
    assert [item["id"] for item in queue.json()["items"]] == [listing_id]

    # Reject without reason -> 422
    no_reason = api_client.post(
        f"/api/v1/admin/listings/{listing_id}/moderate",
        headers=admin_headers,
        json={"action": "reject"},
    )
    assert no_reason.status_code == 422

    # Admin approves -> immediately visible to consumers
    approve_res = api_client.post(
        f"/api/v1/admin/listings/{listing_id}/moderate",
        headers=admin_headers,
        json={"action": "approve"},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["moderation_status"] == "approved"
    assert len(api_client.get("/api/v1/listings").json()["items"]) == 1

    # Approving again -> 409 conflict
    assert (
        api_client.post(
            f"/api/v1/admin/listings/{listing_id}/moderate",
            headers=admin_headers,
            json={"action": "approve"},
        ).status_code
        == 409
    )

    # Admin pauses with reason -> hidden from consumers again
    pause_res = api_client.post(
        f"/api/v1/admin/listings/{listing_id}/moderate",
        headers=admin_headers,
        json={"action": "pause_by_admin", "reason": "Verify unit label with farmer"},
    )
    assert pause_res.status_code == 200
    assert pause_res.json()["moderation_status"] == "paused_by_admin"
    assert pause_res.json()["moderation_reason"] == "Verify unit label with farmer"
    assert api_client.get("/api/v1/listings").json()["items"] == []

    # Verify audit trail recorded admin moderation actions
    events = list(
        db_session.scalars(
            select(AuditEvent)
            .where(AuditEvent.actor_id == admin.id, AuditEvent.target_id == listing_id)
            .order_by(AuditEvent.created_at.asc())
        ).all()
    )
    assert [e.action for e in events] == [
        "listing.moderate.approve",
        "listing.moderate.pause_by_admin",
    ]
    assert events[1].payload_json["reason"] == "Verify unit label with farmer"
