"""Transactional cart, idempotent checkout, simulated payment, and order API tests (Phase 5.2)."""

from collections.abc import Generator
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
from app.domains.products.models import (
    Listing,
    ListingAvailabilityStatus,
    ListingInventory,
    ListingModerationStatus,
    ProduceUnit,
    Product,
)
from app.domains.users.models import Address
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


def _make_address(db: Session, user: User) -> Address:
    addr = Address(
        user_id=user.id,
        label="Home",
        line1="12 Market Road",
        city="Belagavi",
        district="Belagavi",
        state="Karnataka",
        postal_code="590001",
        is_default=True,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr


def _make_listing(
    db: Session,
    farmer: User,
    *,
    title: str = "Farm Tomato",
    price_minor: int = 4000,
    available: Decimal = Decimal("10.000"),
    approved: bool = True,
) -> tuple[Listing, ListingInventory]:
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
        title=title,
        price_minor=price_minor,
        currency="INR",
        unit=ProduceUnit.KG.value,
        availability_status=ListingAvailabilityStatus.AVAILABLE.value,
        moderation_status=(
            ListingModerationStatus.APPROVED.value
            if approved
            else ListingModerationStatus.PENDING_REVIEW.value
        ),
        location_label="Belagavi, Karnataka",
    )
    db.add(listing)
    db.flush()

    inventory = ListingInventory(
        listing_id=listing.id,
        available_quantity=available,
        reserved_quantity=Decimal("0.000"),
        unit=ProduceUnit.KG.value,
    )
    db.add(inventory)
    db.commit()
    db.refresh(listing)
    db.refresh(inventory)
    return listing, inventory


def test_checkout_idempotency_snapshot_immutability_and_simulated_payment_flow(
    db_session: Session,
    api_client: TestClient,
) -> None:
    consumer, c_headers = _make_user(db_session, "c1@kisanlink.local", UserRole.CONSUMER)
    _, other_c_headers = _make_user(db_session, "c2@kisanlink.local", UserRole.CONSUMER)
    farmer, f_headers = _make_user(db_session, "f1@kisanlink.local", UserRole.FARMER)
    _, admin_headers = _make_user(db_session, "a1@kisanlink.local", UserRole.ADMIN)
    address = _make_address(db_session, consumer)
    listing, inventory = _make_listing(
        db_session, farmer, price_minor=4500, available=Decimal("10")
    )

    # Add 2.5 kg to cart
    cart_res = api_client.post(
        "/api/v1/cart/items",
        headers=c_headers,
        json={"listing_id": str(listing.id), "quantity": "2.500"},
    )
    assert cart_res.status_code == 200
    assert cart_res.json()["subtotal_minor"] == 11250

    # Transactional checkout reserves 2.5 kg -> available=7.5, reserved=2.5
    chk1 = api_client.post(
        "/api/v1/orders/checkout",
        headers=c_headers,
        json={"address_id": str(address.id), "idempotency_key": "idem-order-1"},
    )
    assert chk1.status_code == 201
    order_body = chk1.json()
    order_id = order_body["id"]
    intent_id = order_body["simulated_payment"]["intent_id"]
    assert order_body["status"] == "pending_simulated_payment"
    assert order_body["total_minor"] == 11250
    assert order_body["simulated_payment"]["is_simulated"] is True
    assert order_body["simulated_payment"]["status"] == "simulated_pending"

    db_session.refresh(inventory)
    assert inventory.available_quantity == Decimal("7.500")
    assert inventory.reserved_quantity == Decimal("2.500")

    # Idempotent repeat returns exact same order without double-reserving stock
    chk2 = api_client.post(
        "/api/v1/orders/checkout",
        headers=c_headers,
        json={"address_id": str(address.id), "idempotency_key": "idem-order-1"},
    )
    assert chk2.status_code == 201
    assert chk2.json()["id"] == order_id
    db_session.refresh(inventory)
    assert inventory.available_quantity == Decimal("7.500")
    assert inventory.reserved_quantity == Decimal("2.500")

    # Farmer edits listing title & price -> order line snapshot must NOT change
    listing.title = "Renamed Expensive Tomato"
    listing.price_minor = 9999
    db_session.commit()

    order_after_edit = api_client.get(f"/api/v1/orders/{order_id}", headers=c_headers).json()
    assert order_after_edit["lines"][0]["listing_title_snapshot"] == "Farm Tomato"
    assert order_after_edit["lines"][0]["unit_price_minor_snapshot"] == 4500

    # Sensitive payment instrument fields are strictly rejected (422)
    bad_pay = api_client.post(
        f"/api/v1/payments/simulated/{intent_id}/confirm",
        headers=c_headers,
        json={"outcome": "succeed", "card_number": "4111111111111111"},
    )
    assert bad_pay.status_code == 422

    # Simulate failure first -> stays retryable, then succeed -> confirms order & deducts reserved
    fail_res = api_client.post(
        f"/api/v1/payments/simulated/{intent_id}/confirm",
        headers=c_headers,
        json={"outcome": "fail", "failure_reason": "Simulated decline"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["status"] == "simulated_failed"
    assert fail_res.json()["order_status"] == "pending_simulated_payment"

    ok_res = api_client.post(
        f"/api/v1/payments/simulated/{intent_id}/confirm",
        headers=c_headers,
        json={"outcome": "succeed"},
    )
    assert ok_res.status_code == 200
    ok_body = ok_res.json()
    assert ok_body["status"] == "simulated_succeeded"
    assert ok_body["order_status"] == "confirmed"
    assert ok_body["is_simulated"] is True
    assert ok_body["receipt_code"].startswith("SIM-RCPT-")
    assert len(ok_body["attempts"]) == 2

    db_session.refresh(inventory)
    assert inventory.available_quantity == Decimal("7.500")
    assert inventory.reserved_quantity == Decimal("0.000")

    # Succeeded payment cannot revert to failed (409)
    revert_res = api_client.post(
        f"/api/v1/payments/simulated/{intent_id}/confirm",
        headers=c_headers,
        json={"outcome": "fail"},
    )
    assert revert_res.status_code == 409

    # Ownership isolation: other consumer gets 404 on order & receipt
    assert api_client.get(f"/api/v1/orders/{order_id}", headers=other_c_headers).status_code == 404
    assert (
        api_client.get(
            f"/api/v1/payments/simulated/{intent_id}/receipt",
            headers=other_c_headers,
        ).status_code
        == 404
    )

    # Consumer cannot advance fulfillment (403); Farmer advances through completion
    assert (
        api_client.post(
            f"/api/v1/orders/{order_id}/transition",
            headers=c_headers,
            json={"target_status": "preparing"},
        ).status_code
        == 403
    )
    for step in ("preparing", "ready_for_pickup_or_delivery", "completed"):
        t_res = api_client.post(
            f"/api/v1/orders/{order_id}/transition",
            headers=f_headers,
            json={"target_status": step},
        )
        assert t_res.status_code == 200
        assert t_res.json()["status"] == step

    # Completed order cannot be cancelled (409)
    cancel_done = api_client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=admin_headers,
        json={"reason": "Too late"},
    )
    assert cancel_done.status_code == 409

    # Audit events exist for order creation, payment confirmation, and transitions
    actions = set(db_session.scalars(select(AuditEvent.action)).all())
    assert {"order.created", "simulated_payment.confirmed", "order.status_transitioned"}.issubset(
        actions
    )


def test_overselling_prevention_and_cancellation_restock(
    db_session: Session,
    api_client: TestClient,
) -> None:
    consumer1, c1_headers = _make_user(db_session, "race1@kisanlink.local", UserRole.CONSUMER)
    consumer2, c2_headers = _make_user(db_session, "race2@kisanlink.local", UserRole.CONSUMER)
    farmer, _ = _make_user(db_session, "farmer.race@kisanlink.local", UserRole.FARMER)
    addr1 = _make_address(db_session, consumer1)
    addr2 = _make_address(db_session, consumer2)

    unapproved, _ = _make_listing(db_session, farmer, approved=False)
    assert (
        api_client.post(
            "/api/v1/cart/items",
            headers=c1_headers,
            json={"listing_id": str(unapproved.id), "quantity": "1"},
        ).status_code
        == 409
    )

    listing, inventory = _make_listing(db_session, farmer, available=Decimal("5.000"))

    # Both consumers add 4 kg to their carts while 5 kg is available
    assert (
        api_client.post(
            "/api/v1/cart/items",
            headers=c1_headers,
            json={"listing_id": str(listing.id), "quantity": "4"},
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            "/api/v1/cart/items",
            headers=c2_headers,
            json={"listing_id": str(listing.id), "quantity": "4"},
        ).status_code
        == 200
    )

    # Consumer 1 checks out -> succeeds (available=1, reserved=4)
    o1 = api_client.post(
        "/api/v1/orders/checkout",
        headers=c1_headers,
        json={"address_id": str(addr1.id), "idempotency_key": "race-1"},
    )
    assert o1.status_code == 201
    order1_id = o1.json()["id"]
    intent1_id = o1.json()["simulated_payment"]["intent_id"]

    # Consumer 2 checks out -> rejected with 409 INSUFFICIENT_STOCK (never oversells)
    o2 = api_client.post(
        "/api/v1/orders/checkout",
        headers=c2_headers,
        json={"address_id": str(addr2.id), "idempotency_key": "race-2"},
    )
    assert o2.status_code == 409
    db_session.refresh(inventory)
    assert inventory.available_quantity == Decimal("1.000")
    assert inventory.reserved_quantity == Decimal("4.000")

    # Consumer 1 confirms simulated payment then cancels while confirmed -> restocks + refunds
    assert (
        api_client.post(
            f"/api/v1/payments/simulated/{intent1_id}/confirm",
            headers=c1_headers,
            json={"outcome": "succeed"},
        ).status_code
        == 200
    )
    cancel_res = api_client.post(
        f"/api/v1/orders/{order1_id}/cancel",
        headers=c1_headers,
        json={"reason": "Changed plans before preparation"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert cancel_res.json()["simulated_payment"]["status"] == "simulated_refunded"

    db_session.refresh(inventory)
    assert inventory.available_quantity == Decimal("5.000")
    assert inventory.reserved_quantity == Decimal("0.000")
