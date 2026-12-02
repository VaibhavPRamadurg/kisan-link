from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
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


def _seed_farmer_with_private_data(db: Session) -> User:
    farmer = User(
        email="private.farmer@kisanlink.local",
        password_hash=hash_password("ValidPass123!"),
        role=UserRole.FARMER.value,
        is_active=True,
    )
    db.add(farmer)
    db.flush()

    db.add(
        Profile(
            user_id=farmer.id,
            full_name="Asha Patil",
            phone="+91-9876543210",
            farm_name="Green Valley Demo Farm",
        )
    )
    db.add(
        Address(
            user_id=farmer.id,
            label="Secret Farm Plot",
            line1="Survey 42, Private Lane",
            city="Belagavi",
            district="Belagavi",
            state="Karnataka",
            postal_code="590001",
            latitude=Decimal("15.849700"),
            longitude=Decimal("74.497700"),
            is_default=True,
        )
    )
    db.commit()
    return farmer


def _add_listing(
    db: Session,
    *,
    farmer: User,
    product: Product,
    title: str,
    price_minor: int,
    unit: ProduceUnit = ProduceUnit.KG,
    qty: str = "20.000",
    availability: ListingAvailabilityStatus = ListingAvailabilityStatus.AVAILABLE,
    moderation: ListingModerationStatus = ListingModerationStatus.APPROVED,
) -> Listing:
    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title=title,
        price_minor=price_minor,
        currency="INR",
        unit=unit.value,
        availability_status=availability.value,
        moderation_status=moderation.value,
        location_label="Belagavi, Karnataka",
    )
    db.add(listing)
    db.flush()
    db.add(
        ListingInventory(
            listing_id=listing.id,
            available_quantity=Decimal(qty),
            unit=unit.value,
        )
    )
    db.commit()
    return listing


def test_public_listings_enforce_eligibility_and_privacy(
    db_session: Session,
    api_client: TestClient,
) -> None:
    farmer = _seed_farmer_with_private_data(db_session)
    tomato = Product(
        slug="tomato",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db_session.add(tomato)
    db_session.commit()

    eligible = _add_listing(
        db_session,
        farmer=farmer,
        product=tomato,
        title="Eligible Farm Tomatoes",
        price_minor=4000,
    )
    pending = _add_listing(
        db_session,
        farmer=farmer,
        product=tomato,
        title="Pending Tomatoes",
        price_minor=3500,
        moderation=ListingModerationStatus.PENDING_REVIEW,
    )
    paused = _add_listing(
        db_session,
        farmer=farmer,
        product=tomato,
        title="Paused Tomatoes",
        price_minor=3600,
        availability=ListingAvailabilityStatus.PAUSED,
    )
    zero_stock = _add_listing(
        db_session,
        farmer=farmer,
        product=tomato,
        title="Zero Stock Tomatoes",
        price_minor=3700,
        qty="0.000",
    )

    res = api_client.get("/api/v1/listings")
    assert res.status_code == 200
    items = res.json()["items"]
    assert [item["id"] for item in items] == [str(eligible.id)]
    assert items[0]["farmer_display_name"] == "Green Valley Demo Farm"

    # Privacy invariant: private farmer fields must never leak into public payload
    raw_payload = res.text
    for forbidden_secret in (
        "private.farmer@kisanlink.local",
        "9876543210",
        "Survey 42",
        "15.8497",
        "74.4977",
    ):
        assert forbidden_secret not in raw_payload

    # Detail route returns 200 for eligible, 404 for ineligible
    detail_ok = api_client.get(f"/api/v1/listings/{eligible.id}")
    assert detail_ok.status_code == 200
    assert detail_ok.json()["title"] == "Eligible Farm Tomatoes"
    assert "private.farmer@kisanlink.local" not in detail_ok.text

    for hidden in (pending, paused, zero_stock):
        assert api_client.get(f"/api/v1/listings/{hidden.id}").status_code == 404


def test_public_listings_filters_sorting_and_cursor_pagination(
    db_session: Session,
    api_client: TestClient,
) -> None:
    farmer = _seed_farmer_with_private_data(db_session)
    tomato = Product(
        slug="tomato",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    mango = Product(
        slug="mango",
        name="Alphonso Mango",
        category="Fruits",
        default_unit=ProduceUnit.CRATE.value,
        is_active=True,
    )
    db_session.add_all([tomato, mango])
    db_session.commit()

    l1 = _add_listing(
        db_session, farmer=farmer, product=tomato, title="Roma Tomato", price_minor=3000
    )
    l2 = _add_listing(
        db_session, farmer=farmer, product=tomato, title="Cherry Tomato", price_minor=5500
    )
    l3 = _add_listing(
        db_session,
        farmer=farmer,
        product=mango,
        title="Ratnagiri Alphonso Box",
        price_minor=120000,
        unit=ProduceUnit.CRATE,
    )

    # Category, unit, search, and price filters
    fruits_res = api_client.get("/api/v1/listings", params={"category": "Fruits"})
    assert len(fruits_res.json()["items"]) == 1
    assert len(api_client.get("/api/v1/listings", params={"unit": "crate"}).json()["items"]) == 1
    assert len(api_client.get("/api/v1/listings", params={"q": "cherry"}).json()["items"]) == 1
    price_filtered = api_client.get(
        "/api/v1/listings",
        params={"min_price_minor": 2000, "max_price_minor": 6000},
    ).json()["items"]
    assert {item["id"] for item in price_filtered} == {str(l1.id), str(l2.id)}

    # Invalid sort and inverted price range return 422
    assert api_client.get("/api/v1/listings", params={"sort": "random"}).status_code == 422
    assert (
        api_client.get(
            "/api/v1/listings", params={"min_price_minor": 9000, "max_price_minor": 1000}
        ).status_code
        == 422
    )

    # Sort by price_minor ascending with cursor pagination (limit=2)
    p1 = api_client.get("/api/v1/listings", params={"sort": "price_minor", "limit": 2})
    assert p1.status_code == 200
    b1 = p1.json()
    assert [item["id"] for item in b1["items"]] == [str(l1.id), str(l2.id)]
    assert b1["next_cursor"] is not None

    p2 = api_client.get(
        "/api/v1/listings",
        params={"sort": "price_minor", "limit": 2, "cursor": b1["next_cursor"]},
    )
    assert p2.status_code == 200
    b2 = p2.json()
    assert [item["id"] for item in b2["items"]] == [str(l3.id)]
    assert b2["next_cursor"] is None

    # Reusing a price_minor cursor with a different sort returns 422
    mismatch = api_client.get(
        "/api/v1/listings",
        params={"sort": "-created_at", "cursor": b1["next_cursor"]},
    )
    assert mismatch.status_code == 422
