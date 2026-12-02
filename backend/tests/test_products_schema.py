from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.domains.auth.models import User, UserRole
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


def _create_farmer_and_product(db: Session) -> tuple[User, Product]:
    farmer = User(
        email="farmer.schema@kisanlink.local",
        password_hash="argon2-placeholder-hash",
        role=UserRole.FARMER.value,
        is_active=True,
    )
    product = Product(
        slug="tomato-local",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db.add_all([farmer, product])
    db.flush()
    return farmer, product


def test_product_and_listing_tables_registered_on_metadata() -> None:
    tables = set(Base.metadata.tables.keys())
    assert {"products", "listings", "listing_inventory"}.issubset(tables)


def test_listing_rejects_non_positive_price_minor(db_session: Session) -> None:
    farmer, product = _create_farmer_and_product(db_session)
    db_session.add(
        Listing(
            farmer_id=farmer.id,
            product_id=product.id,
            title="Zero Price Tomato",
            price_minor=0,
            currency="INR",
            unit=ProduceUnit.KG.value,
            location_label="Belagavi, Karnataka",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_listing_rejects_invalid_unit_and_statuses(db_session: Session) -> None:
    farmer, product = _create_farmer_and_product(db_session)
    db_session.add(
        Listing(
            farmer_id=farmer.id,
            product_id=product.id,
            title="Bad Unit Tomato",
            price_minor=4500,
            currency="INR",
            unit="truckload",
            location_label="Belagavi, Karnataka",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    farmer, product = _create_farmer_and_product(db_session)
    db_session.add(
        Listing(
            farmer_id=farmer.id,
            product_id=product.id,
            title="Bad Moderation Status",
            price_minor=4500,
            currency="INR",
            unit=ProduceUnit.KG.value,
            moderation_status="auto_verified",
            location_label="Belagavi, Karnataka",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_listing_inventory_rejects_negative_quantities(db_session: Session) -> None:
    farmer, product = _create_farmer_and_product(db_session)
    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title="Fresh Roma Tomato",
        price_minor=3800,
        currency="INR",
        unit=ProduceUnit.KG.value,
        location_label="Belagavi, Karnataka",
    )
    db_session.add(listing)
    db_session.flush()

    db_session.add(
        ListingInventory(
            listing_id=listing.id,
            available_quantity=Decimal("-0.500"),
            reserved_quantity=Decimal("0.000"),
            unit=ProduceUnit.KG.value,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_valid_listing_and_inventory_persist_with_safe_defaults(db_session: Session) -> None:
    farmer, product = _create_farmer_and_product(db_session)
    listing = Listing(
        farmer_id=farmer.id,
        product_id=product.id,
        title="Organic Farm Tomato",
        price_minor=4200,
        currency="INR",
        unit=ProduceUnit.KG.value,
        location_label="Belagavi, Karnataka",
    )
    db_session.add(listing)
    db_session.flush()

    inventory = ListingInventory(
        listing_id=listing.id,
        available_quantity=Decimal("25.500"),
        unit=ProduceUnit.KG.value,
    )
    db_session.add(inventory)
    db_session.commit()

    assert listing.availability_status == ListingAvailabilityStatus.AVAILABLE.value
    assert listing.moderation_status == ListingModerationStatus.PENDING_REVIEW.value
    assert listing.media_keys == []
    assert inventory.reserved_quantity == Decimal("0.000")


def test_get_products_returns_only_active_and_filters_by_category(
    db_session: Session,
    api_client: TestClient,
) -> None:
    db_session.add_all(
        [
            Product(
                slug="tomato",
                name="Tomato",
                category="Vegetables",
                default_unit=ProduceUnit.KG.value,
                is_active=True,
            ),
            Product(
                slug="mango-alphonso",
                name="Alphonso Mango",
                category="Fruits",
                default_unit=ProduceUnit.CRATE.value,
                is_active=True,
            ),
            Product(
                slug="archived-crop",
                name="Archived Crop",
                category="Vegetables",
                default_unit=ProduceUnit.KG.value,
                is_active=False,
            ),
        ]
    )
    db_session.commit()

    res_all = api_client.get("/api/v1/products")
    assert res_all.status_code == 200
    body_all = res_all.json()
    assert [item["slug"] for item in body_all["items"]] == ["mango-alphonso", "tomato"]

    res_veg = api_client.get("/api/v1/products", params={"category": "Vegetables"})
    assert res_veg.status_code == 200
    body_veg = res_veg.json()
    assert [item["slug"] for item in body_veg["items"]] == ["tomato"]
