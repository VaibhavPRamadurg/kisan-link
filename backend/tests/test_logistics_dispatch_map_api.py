"""Tests for Admin Shared-Delivery Dispatch Map API & Order Coordinate Snapshots (Phase 9A.1)."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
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
from app.domains.users.models import Address, Profile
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


def _make_user(
    db: Session,
    email: str,
    role: UserRole,
    full_name: str = "Test User",
    farm_name: str | None = None,
) -> tuple[User, dict[str, str]]:
    user = User(
        email=email,
        password_hash=hash_password("StrongPass123!"),
        role=role.value,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(Profile(user_id=user.id, full_name=full_name, farm_name=farm_name))
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.id, role=role)
    return user, {"Authorization": f"Bearer {token}"}


def _make_listing(db: Session, *, farmer: User) -> tuple[Product, Listing]:
    product = Product(
        slug=f"tomato-{uuid4().hex[:6]}",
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
        title="Fresh Farm Tomatoes",
        unit=ProduceUnit.KG.value,
        price_minor=4500,
        currency="INR",
        location_label="Nashik",
        availability_status=ListingAvailabilityStatus.AVAILABLE.value,
        moderation_status=ListingModerationStatus.APPROVED.value,
    )
    db.add(listing)
    db.flush()
    db.add(
        ListingInventory(
            listing_id=listing.id,
            available_quantity=Decimal("50.000"),
            unit=ProduceUnit.KG.value,
        )
    )
    db.commit()
    db.refresh(product)
    db.refresh(listing)
    return product, listing


def test_checkout_snapshots_address_coordinates(
    api_client: TestClient,
    db_session: Session,
) -> None:
    farmer, _ = _make_user(db_session, "farmer-snap@example.com", UserRole.FARMER, "Ramesh")
    consumer, consumer_headers = _make_user(
        db_session, "consumer-snap@example.com", UserRole.CONSUMER, "Anita"
    )
    _, listing = _make_listing(db_session, farmer=farmer)

    addr = Address(
        user_id=consumer.id,
        label="Home",
        line1="12 Green Lane",
        city="Pune",
        district="Pune",
        state="Maharashtra",
        postal_code="411001",
        latitude=Decimal("18.520430"),
        longitude=Decimal("73.856744"),
        is_default=True,
    )
    db_session.add(addr)
    db_session.commit()
    db_session.refresh(addr)

    cart_res = api_client.post(
        "/api/v1/cart/items",
        headers=consumer_headers,
        json={"listing_id": str(listing.id), "quantity": "2.000"},
    )
    assert cart_res.status_code == 200

    checkout_res = api_client.post(
        "/api/v1/orders/checkout",
        headers=consumer_headers,
        json={"address_id": str(addr.id), "idempotency_key": f"geo-{uuid4().hex[:8]}"},
    )
    assert checkout_res.status_code == 201
    snapshot = checkout_res.json()["delivery_address_snapshot"]
    assert snapshot["latitude"] == pytest.approx(18.52043)
    assert snapshot["longitude"] == pytest.approx(73.856744)


def test_admin_dispatch_map_returns_pickups_dropoffs_and_enforces_rbac(
    api_client: TestClient,
    db_session: Session,
) -> None:
    _, admin_headers = _make_user(db_session, "admin-map@example.com", UserRole.ADMIN, "Admin")
    farmer, farmer_headers = _make_user(
        db_session,
        "farmer-map@example.com",
        UserRole.FARMER,
        "Suresh",
        farm_name="Green Valley Farm",
    )
    consumer1, consumer_headers = _make_user(
        db_session, "consumer1-map@example.com", UserRole.CONSUMER, "Meera"
    )
    consumer2, _ = _make_user(db_session, "consumer2-map@example.com", UserRole.CONSUMER, "Kiran")

    # Farmer has geo-tagged pickup address
    db_session.add(
        Address(
            user_id=farmer.id,
            label="Main Farm Gate",
            line1="Plot 4, Satpur",
            city="Nashik",
            district="Nashik",
            state="Maharashtra",
            postal_code="422001",
            latitude=Decimal("19.997453"),
            longitude=Decimal("73.789802"),
            is_default=True,
        )
    )
    db_session.commit()

    product, listing = _make_listing(db_session, farmer=farmer)

    # Order 1 has dropoff coordinates in snapshot
    order1 = Order(
        consumer_id=consumer1.id,
        idempotency_key=f"ord1-{uuid4().hex[:6]}",
        status=OrderStatus.CONFIRMED.value,
        currency="INR",
        subtotal_minor=9000,
        total_minor=9000,
        delivery_address_snapshot={
            "label": "Home",
            "line1": "101 MG Road",
            "city": "Nashik",
            "district": "Nashik",
            "state": "Maharashtra",
            "postal_code": "422002",
            "latitude": 20.0059,
            "longitude": 73.7897,
        },
    )
    # Order 2 has no coordinates anywhere (tests unmapped tracking)
    order2 = Order(
        consumer_id=consumer2.id,
        idempotency_key=f"ord2-{uuid4().hex[:6]}",
        status=OrderStatus.CONFIRMED.value,
        currency="INR",
        subtotal_minor=4500,
        total_minor=4500,
        delivery_address_snapshot={
            "label": "Office",
            "line1": "202 College Road",
            "city": "Nashik",
            "district": "Nashik",
            "state": "Maharashtra",
            "postal_code": "422005",
        },
    )
    db_session.add_all([order1, order2])
    db_session.flush()
    db_session.add_all(
        [
            OrderLine(
                order_id=order1.id,
                listing_id=listing.id,
                farmer_id=farmer.id,
                product_id=product.id,
                listing_title_snapshot=listing.title,
                product_name_snapshot=product.name,
                unit_snapshot=ProduceUnit.KG.value,
                unit_price_minor_snapshot=4500,
                quantity=Decimal("2.000"),
                line_total_minor=9000,
                currency="INR",
            ),
            OrderLine(
                order_id=order2.id,
                listing_id=listing.id,
                farmer_id=farmer.id,
                product_id=product.id,
                listing_title_snapshot=listing.title,
                product_name_snapshot=product.name,
                unit_snapshot=ProduceUnit.KG.value,
                unit_price_minor_snapshot=4500,
                quantity=Decimal("1.000"),
                line_total_minor=4500,
                currency="INR",
            ),
        ]
    )
    db_session.commit()

    # Create service area & delivery batch
    area_res = api_client.post(
        "/api/v1/admin/logistics/service-areas",
        headers=admin_headers,
        json={
            "slug": "nashik-metro",
            "name": "Nashik Metro Corridor",
            "district": "Nashik",
            "state": "Maharashtra",
            "postal_prefixes": ["422"],
        },
    )
    assert area_res.status_code == 201
    area_id = area_res.json()["id"]

    start = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    end = (datetime.now(UTC) + timedelta(hours=6)).isoformat()
    batch_res = api_client.post(
        "/api/v1/admin/logistics/batches",
        headers=admin_headers,
        json={
            "service_area_id": area_id,
            "batch_code": "NSK-MAP-01",
            "route_label": "Nashik Central Loop",
            "window_start_at": start,
            "window_end_at": end,
            "max_weight_kg": "50.000",
            "max_orders": 10,
            "handling_mode": "ambient",
        },
    )
    assert batch_res.status_code == 201
    batch_id = batch_res.json()["id"]

    for oid in (order1.id, order2.id):
        assign_res = api_client.post(
            f"/api/v1/admin/logistics/batches/{batch_id}/assign",
            headers=admin_headers,
            json={
                "order_id": str(oid),
                "estimated_weight_kg": "5.000",
                "handling_requirement": "ambient",
            },
        )
        assert assign_res.status_code == 200

    # Non-admins must be blocked (403)
    assert (
        api_client.get(
            f"/api/v1/admin/logistics/batches/{batch_id}/map", headers=farmer_headers
        ).status_code
        == 403
    )
    assert (
        api_client.get(
            f"/api/v1/admin/logistics/batches/{batch_id}/map", headers=consumer_headers
        ).status_code
        == 403
    )

    # Admin receives deduplicated pickup stop + 2 dropoff stops
    map_res = api_client.get(
        f"/api/v1/admin/logistics/batches/{batch_id}/map", headers=admin_headers
    )
    assert map_res.status_code == 200
    body = map_res.json()
    assert body["batch_code"] == "NSK-MAP-01"
    assert body["is_live_tracking"] is False
    assert "not live vehicle GPS" in body["coordinate_source_note"]

    # 1 deduplicated farmer pickup serving both orders
    assert len(body["pickup_stops"]) == 1
    pickup = body["pickup_stops"][0]
    assert pickup["stop_type"] == "pickup"
    assert "Green Valley Farm" in pickup["label"]
    assert pickup["has_coordinates"] is True
    assert pickup["latitude"] == pytest.approx(19.997453)
    assert pickup["longitude"] == pytest.approx(73.789802)
    assert len(pickup["related_order_ids"]) == 2

    # 2 consumer dropoffs: 1 mapped, 1 unmapped
    assert len(body["dropoff_stops"]) == 2
    assert body["mapped_stops_count"] == 2  # 1 pickup + 1 dropoff
    assert body["unmapped_stops_count"] == 1  # order2 missing coords

    # Unknown batch returns 404
    assert (
        api_client.get(
            f"/api/v1/admin/logistics/batches/{uuid4()}/map", headers=admin_headers
        ).status_code
        == 404
    )
