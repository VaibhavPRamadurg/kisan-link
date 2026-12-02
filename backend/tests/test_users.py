from collections.abc import Generator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
from app.domains.users.models import Profile
from app.main import app


@pytest.fixture
def users_env() -> Generator[
    tuple[TestClient, sessionmaker[Session], dict[str, tuple[UUID, str]]],
    None,
    None,
]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    identities: dict[str, tuple[UUID, str]] = {}
    with TestingSession() as db:
        for role in (UserRole.FARMER, UserRole.CONSUMER, UserRole.ADMIN):
            user = User(
                email=f"{role.value}@example.com",
                password_hash=hash_password("StrongPassword123!"),
                role=role.value,
                is_active=True,
            )
            db.add(user)
            db.flush()
            db.add(Profile(user_id=user.id, full_name=f"{role.value.title()} Name"))
            token = create_access_token(user_id=user.id, role=role.value)
            identities[role.value] = (user.id, token)
        db.commit()

    try:
        with TestClient(app) as client:
            yield client, TestingSession, identities
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_read_and_update_own_profile(
    users_env: tuple[TestClient, sessionmaker[Session], dict[str, tuple[UUID, str]]],
) -> None:
    client, _session_factory, identities = users_env
    _farmer_id, farmer_token = identities["farmer"]
    headers = {"Authorization": f"Bearer {farmer_token}"}

    initial = client.get("/api/v1/users/me/profile", headers=headers)
    assert initial.status_code == 200
    assert initial.json()["full_name"] == "Farmer Name"

    updated = client.patch(
        "/api/v1/users/me/profile",
        headers=headers,
        json={
            "full_name": "Asha Patil",
            "phone": "+91-9876543210",
            "farm_name": "Green Valley Farm",
            "bio": "Organic vegetables in Belagavi district.",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["full_name"] == "Asha Patil"
    assert body["farm_name"] == "Green Valley Farm"
    assert body["phone"] == "+91-9876543210"


def test_address_crud_defaults_and_coordinate_validation(
    users_env: tuple[TestClient, sessionmaker[Session], dict[str, tuple[UUID, str]]],
) -> None:
    client, _session_factory, identities = users_env
    _farmer_id, farmer_token = identities["farmer"]
    headers = {"Authorization": f"Bearer {farmer_token}"}

    # Reject half coordinate pair and out-of-range latitude
    half_pair = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "label": "Farm",
            "line1": "Plot 12",
            "city": "Belagavi",
            "district": "Belagavi",
            "state": "Karnataka",
            "postal_code": "590001",
            "latitude": "15.849700",
        },
    )
    assert half_pair.status_code == 422

    bad_lat = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "label": "Farm",
            "line1": "Plot 12",
            "city": "Belagavi",
            "district": "Belagavi",
            "state": "Karnataka",
            "postal_code": "590001",
            "latitude": "95.000000",
            "longitude": "74.497700",
        },
    )
    assert bad_lat.status_code == 422

    first = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "label": "Main Farm",
            "line1": "Survey 42, River Road",
            "city": "Belagavi",
            "district": "Belagavi",
            "state": "Karnataka",
            "postal_code": "590001",
            "latitude": "15.849700",
            "longitude": "74.497700",
            "is_default": True,
        },
    )
    assert first.status_code == 201
    first_id = first.json()["id"]
    assert first.json()["is_default"] is True
    assert first.json()["latitude"] == "15.849700"

    second = client.post(
        "/api/v1/users/me/addresses",
        headers=headers,
        json={
            "label": "Collection Point",
            "line1": "Market Yard Gate 2",
            "city": "Belagavi",
            "district": "Belagavi",
            "state": "Karnataka",
            "postal_code": "590002",
            "is_default": True,
        },
    )
    assert second.status_code == 201

    listing = client.get("/api/v1/users/me/addresses", headers=headers)
    assert listing.status_code == 200
    items = listing.json()
    assert len(items) == 2
    assert items[0]["label"] == "Collection Point"
    assert items[0]["is_default"] is True
    assert items[1]["id"] == first_id
    assert items[1]["is_default"] is False

    deleted = client.delete(f"/api/v1/users/me/addresses/{first_id}", headers=headers)
    assert deleted.status_code == 204


def test_cross_user_address_access_returns_not_found(
    users_env: tuple[TestClient, sessionmaker[Session], dict[str, tuple[UUID, str]]],
) -> None:
    client, _session_factory, identities = users_env
    _farmer_id, farmer_token = identities["farmer"]
    _consumer_id, consumer_token = identities["consumer"]

    created = client.post(
        "/api/v1/users/me/addresses",
        headers={"Authorization": f"Bearer {farmer_token}"},
        json={
            "label": "Private Farm",
            "line1": "Lane 1",
            "city": "Dharwad",
            "district": "Dharwad",
            "state": "Karnataka",
            "postal_code": "580001",
        },
    )
    address_id = created.json()["id"]

    patch_attempt = client.patch(
        f"/api/v1/users/me/addresses/{address_id}",
        headers={"Authorization": f"Bearer {consumer_token}"},
        json={"label": "Hijacked"},
    )
    assert patch_attempt.status_code == 404
    assert patch_attempt.json()["error"]["code"] == "not_found"

    delete_attempt = client.delete(
        f"/api/v1/users/me/addresses/{address_id}",
        headers={"Authorization": f"Bearer {consumer_token}"},
    )
    assert delete_attempt.status_code == 404


def test_admin_profile_override_is_restricted_and_audited(
    users_env: tuple[TestClient, sessionmaker[Session], dict[str, tuple[UUID, str]]],
) -> None:
    client, session_factory, identities = users_env
    farmer_id, farmer_token = identities["farmer"]
    _consumer_id, consumer_token = identities["consumer"]
    admin_id, admin_token = identities["admin"]

    forbidden = client.patch(
        f"/api/v1/users/{farmer_id}/profile",
        headers={"Authorization": f"Bearer {consumer_token}"},
        json={"full_name": "Unauthorized Change", "reason": "Should fail"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "forbidden"

    self_forbidden = client.patch(
        f"/api/v1/users/{farmer_id}/profile",
        headers={"Authorization": f"Bearer {farmer_token}"},
        json={"full_name": "Self Admin Call", "reason": "Should fail"},
    )
    assert self_forbidden.status_code == 403

    override = client.patch(
        f"/api/v1/users/{farmer_id}/profile",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "full_name": "Verified Farmer Name",
            "reason": "Corrected spelling after KYC support ticket #104",
        },
    )
    assert override.status_code == 200
    assert override.json()["full_name"] == "Verified Farmer Name"

    with session_factory() as db:
        event = db.scalar(
            select(AuditEvent).where(AuditEvent.action == "user.profile.admin_override")
        )
        assert event is not None
        assert event.actor_id == admin_id
        assert event.payload_json["target_user_id"] == str(farmer_id)
        assert event.payload_json["changed_fields"] == ["full_name"]
        assert "KYC support ticket" in event.payload_json["reason"]
