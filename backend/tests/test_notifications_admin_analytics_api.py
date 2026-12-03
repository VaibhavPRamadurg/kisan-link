"""Notifications inbox, admin audit/users, and privacy-aware analytics API tests (Phase 7.2)."""

from collections.abc import Generator
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
from app.domains.orders.models import Order, OrderLine, OrderStatus
from app.domains.products.models import (
    Listing,
    ListingAvailabilityStatus,
    ListingInventory,
    ListingModerationStatus,
    ProduceUnit,
    Product,
)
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


def test_moderation_emits_in_app_notification_and_enforces_inbox_ownership(
    db_session: Session,
    api_client: TestClient,
) -> None:
    farmer, f_headers = _make_user(db_session, "f.notif@kisanlink.local", UserRole.FARMER)
    _, consumer_headers = _make_user(db_session, "c.notif@kisanlink.local", UserRole.CONSUMER)
    _, admin_headers = _make_user(db_session, "a.notif@kisanlink.local", UserRole.ADMIN)

    product = Product(
        slug=f"tomato-{uuid4().hex[:6]}",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db_session.add(product)
    db_session.flush()
    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title="Heirloom Tomato",
        price_minor=4000,
        currency="INR",
        unit=ProduceUnit.KG.value,
        availability_status=ListingAvailabilityStatus.AVAILABLE.value,
        moderation_status=ListingModerationStatus.PENDING_REVIEW.value,
        location_label="Belagavi, Karnataka",
    )
    db_session.add(listing)
    db_session.flush()
    db_session.add(
        ListingInventory(
            listing_id=listing.id,
            available_quantity=Decimal("10.000"),
            reserved_quantity=Decimal("0.000"),
            unit=ProduceUnit.KG.value,
        )
    )
    db_session.commit()

    # Admin approves listing -> farmer receives an in-app notification
    mod_res = api_client.post(
        f"/api/v1/admin/listings/{listing.id}/moderate",
        headers=admin_headers,
        json={"action": "approve"},
    )
    assert mod_res.status_code == 200

    inbox = api_client.get("/api/v1/notifications", headers=f_headers)
    assert inbox.status_code == 200
    body = inbox.json()
    assert body["unread_count"] == 1
    assert len(body["items"]) == 1
    notif_id = body["items"][0]["id"]
    assert "Heirloom Tomato" in body["items"][0]["title"]

    # Another user cannot mark farmer's notification read (404)
    assert (
        api_client.post(
            f"/api/v1/notifications/{notif_id}/read", headers=consumer_headers
        ).status_code
        == 404
    )

    # Farmer marks it read -> unread_count becomes 0
    read_res = api_client.post(f"/api/v1/notifications/{notif_id}/read", headers=f_headers)
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True
    assert api_client.get("/api/v1/notifications", headers=f_headers).json()["unread_count"] == 0

    # Preferences endpoint explicitly discloses external channels are disabled
    pref_res = api_client.patch(
        "/api/v1/notifications/preferences",
        headers=f_headers,
        json={"muted_event_types": ["listing.moderated"]},
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["muted_event_types"] == ["listing.moderated"]
    assert "disabled" in pref_res.json()["external_channels_note"].lower()


def test_admin_audit_users_and_privacy_aware_analytics_boundaries(
    db_session: Session,
    api_client: TestClient,
) -> None:
    farmer, f_headers = _make_user(db_session, "f.an@kisanlink.local", UserRole.FARMER)
    consumer, c_headers = _make_user(db_session, "c.an@kisanlink.local", UserRole.CONSUMER)
    _, admin_headers = _make_user(db_session, "a.an@kisanlink.local", UserRole.ADMIN)

    # Non-admins rejected on admin ops & admin analytics
    for headers in (f_headers, c_headers):
        assert api_client.get("/api/v1/admin/users", headers=headers).status_code == 403
        assert api_client.get("/api/v1/admin/audit-events", headers=headers).status_code == 403
        assert api_client.get("/api/v1/analytics/admin/summary", headers=headers).status_code == 403

    # Consumer rejected on farmer analytics
    assert api_client.get("/api/v1/analytics/farmer/summary", headers=c_headers).status_code == 403

    # Seed an approved listing and a confirmed order
    product = Product(
        slug=f"onion-{uuid4().hex[:6]}",
        name="Red Onion",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db_session.add(product)
    db_session.flush()
    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title="Red Onion Lot",
        price_minor=3000,
        currency="INR",
        unit=ProduceUnit.KG.value,
        availability_status=ListingAvailabilityStatus.AVAILABLE.value,
        moderation_status=ListingModerationStatus.APPROVED.value,
        location_label="Belagavi, Karnataka",
    )
    db_session.add(listing)
    db_session.flush()
    order = Order(
        consumer_id=consumer.id,
        idempotency_key="an-idem-1",
        status=OrderStatus.CONFIRMED.value,
        currency="INR",
        subtotal_minor=9000,
        total_minor=9000,
        delivery_address_snapshot={"city": "Belagavi", "state": "Karnataka"},
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderLine(
            order_id=order.id,
            listing_id=listing.id,
            farmer_id=farmer.id,
            product_id=product.id,
            listing_title_snapshot=listing.title,
            product_name_snapshot=product.name,
            unit_snapshot=ProduceUnit.KG.value,
            unit_price_minor_snapshot=3000,
            quantity=Decimal("3.000"),
            line_total_minor=9000,
            currency="INR",
        )
    )
    db_session.commit()

    # Admin users excludes sensitive fields (no password_hash, email, phone)
    users_res = api_client.get("/api/v1/admin/users", headers=admin_headers)
    assert users_res.status_code == 200
    first_user = users_res.json()["items"][0]
    assert "password_hash" not in first_user
    assert "email" not in first_user

    # Admin analytics returns aggregate counts + simulated GMV
    admin_an = api_client.get("/api/v1/analytics/admin/summary", headers=admin_headers)
    assert admin_an.status_code == 200
    a_body = admin_an.json()
    assert a_body["simulated_gmv_minor"] == 9000
    assert a_body["users_by_role"]["farmer"] >= 1
    assert a_body["listings_by_moderation_status"]["approved"] >= 1

    # Farmer analytics returns own listing & simulated sales totals
    farmer_an = api_client.get("/api/v1/analytics/farmer/summary", headers=f_headers)
    assert farmer_an.status_code == 200
    f_body = farmer_an.json()
    assert f_body["total_listings"] == 1
    assert f_body["approved_listings"] == 1
    assert f_body["simulated_sales_minor"] == 9000
    assert Decimal(f_body["total_quantity_sold"]) == Decimal("3.000")

    # Audit events search works cleanly
    audit_res = api_client.get("/api/v1/admin/audit-events", headers=admin_headers)
    assert audit_res.status_code == 200
    assert "items" in audit_res.json()
