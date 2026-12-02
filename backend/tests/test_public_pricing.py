"""Public price read APIs, filtering, unit normalization, and summary tests (Phase 3.3)."""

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
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
from app.domains.pricing.estimator import PriceEstimateResult, record_price_estimate
from app.domains.pricing.models import (
    PriceObservation,
    PriceSource,
    PriceSourceKind,
    PriceVerificationStatus,
)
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


def _seed_base(
    db: Session,
) -> tuple[User, dict[str, Product], dict[str, PriceSource]]:
    admin = User(
        email="admin.pub@kisanlink.local",
        password_hash=hash_password("StrongPass123!"),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    products = {
        "tomato": Product(
            slug="tomato",
            name="Tomato",
            category="Vegetables",
            default_unit=ProduceUnit.KG.value,
            is_active=True,
        ),
        "rice": Product(
            slug="rice-sona-masoori",
            name="Sona Masoori Rice",
            category="Grains & Pulses",
            default_unit=ProduceUnit.QUINTAL.value,
            is_active=True,
        ),
        "mango": Product(
            slug="mango-alphonso",
            name="Alphonso Mango",
            category="Fruits",
            default_unit=ProduceUnit.CRATE.value,
            is_active=True,
        ),
        "spinach": Product(
            slug="spinach",
            name="Spinach",
            category="Vegetables",
            default_unit=ProduceUnit.BUNCH.value,
            is_active=True,
        ),
    }
    sources = {
        "manual": PriceSource(
            slug="belagavi-apmc",
            name="Belagavi APMC Bulletin",
            source_kind=PriceSourceKind.MANUAL.value,
            default_stale_after_hours=48,
        ),
        "estimated": PriceSource(
            slug="median-estimator",
            name="7-Day Median Estimator",
            source_kind=PriceSourceKind.ESTIMATED.value,
            default_stale_after_hours=48,
        ),
        "demo": PriceSource(
            slug="demo-bulletin",
            name="Demo Mandi Bulletin",
            source_kind=PriceSourceKind.DEMO.value,
            default_stale_after_hours=48,
        ),
    }
    db.add(admin)
    db.add_all(products.values())
    db.add_all(sources.values())
    db.commit()
    return admin, products, sources


def test_list_prices_pagination_filters_and_unit_normalization(
    db_session: Session,
    api_client: TestClient,
) -> None:
    admin, products, sources = _seed_base(db_session)
    now = datetime.now(UTC)

    db_session.add_all(
        [
            PriceObservation(
                product_id=products["tomato"].id,
                source_id=sources["manual"].id,
                verification_status=PriceVerificationStatus.VERIFIED.value,
                price_minor=4000,
                currency="INR",
                unit=ProduceUnit.KG.value,
                market_name="Belagavi APMC",
                district="Belagavi",
                state="Karnataka",
                observed_at=now - timedelta(hours=2),
                recorded_by_user_id=admin.id,
            ),
            PriceObservation(
                product_id=products["rice"].id,
                source_id=sources["manual"].id,
                verification_status=PriceVerificationStatus.VERIFIED.value,
                price_minor=540000,
                currency="INR",
                unit=ProduceUnit.QUINTAL.value,
                market_name="Ballari APMC",
                district="Ballari",
                state="Karnataka",
                observed_at=now - timedelta(hours=4),
                recorded_by_user_id=admin.id,
            ),
            PriceObservation(
                product_id=products["mango"].id,
                source_id=sources["demo"].id,
                verification_status=PriceVerificationStatus.DEMO.value,
                price_minor=150000,
                currency="INR",
                unit=ProduceUnit.CRATE.value,
                market_name="Ratnagiri Yard",
                district="Ratnagiri",
                state="Maharashtra",
                observed_at=now - timedelta(hours=6),
                recorded_by_user_id=admin.id,
            ),
        ]
    )
    db_session.commit()

    # Cursor pagination with limit=2
    page1 = api_client.get("/api/v1/prices", params={"limit": 2, "display_unit": "kg"})
    assert page1.status_code == 200
    body1 = page1.json()
    assert len(body1["items"]) == 2
    assert body1["next_cursor"] is not None

    # Second item is quintal rice -> normalized to 5400 paise/kg while preserving original 540000
    rice_item = body1["items"][1]
    assert rice_item["product_slug"] == "rice-sona-masoori"
    assert rice_item["price_minor"] == 540000
    assert rice_item["unit"] == "quintal"
    assert rice_item["display_price_minor"] == 5400
    assert rice_item["display_unit"] == "kg"

    page2 = api_client.get(
        "/api/v1/prices",
        params={"limit": 2, "cursor": body1["next_cursor"], "display_unit": "kg"},
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert len(body2["items"]) == 1
    assert body2["next_cursor"] is None
    # Incompatible unit (crate -> kg) leaves display_price_minor None rather than guessing
    mango_item = body2["items"][0]
    assert mango_item["product_slug"] == "mango-alphonso"
    assert mango_item["display_price_minor"] is None
    assert mango_item["display_unit"] is None

    # Filters: state + verification_status
    filtered = api_client.get(
        "/api/v1/prices",
        params={"state": "Karnataka", "verification_status": "verified"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 2

    # Malformed cursor -> 422
    bad_cursor = api_client.get("/api/v1/prices", params={"cursor": "not-valid-base64!!!"})
    assert bad_cursor.status_code == 422


def test_product_summary_separates_verified_estimate_stale_and_unavailable(
    db_session: Session,
    api_client: TestClient,
) -> None:
    admin, products, sources = _seed_base(db_session)
    now = datetime.now(UTC)

    # 1. Zero observations -> honest unavailable
    unavail = api_client.get(f"/api/v1/prices/products/{products['spinach'].id}/summary")
    assert unavail.status_code == 200
    u_body = unavail.json()
    assert u_body["overall_status"] == "unavailable"
    assert u_body["latest_verified"] is None
    assert u_body["latest_estimate"] is None
    assert u_body["latest_unverified_or_demo"] is None
    assert u_body["total_observations"] == 0

    # 2. Tomato: fresh verified + newer estimate via estimator interface (must NOT overwrite)
    db_session.add(
        PriceObservation(
            product_id=products["tomato"].id,
            source_id=sources["manual"].id,
            verification_status=PriceVerificationStatus.VERIFIED.value,
            price_minor=3900,
            currency="INR",
            unit=ProduceUnit.KG.value,
            market_name="Belagavi APMC",
            district="Belagavi",
            state="Karnataka",
            observed_at=now - timedelta(hours=5),
            recorded_by_user_id=admin.id,
        )
    )
    db_session.commit()

    record_price_estimate(
        db_session,
        actor=admin,
        product_id=products["tomato"].id,
        source_id=sources["estimated"].id,
        market_name="Belagavi APMC",
        district="Belagavi",
        state="Karnataka",
        estimate=PriceEstimateResult(
            price_minor=4150,
            currency="INR",
            unit=ProduceUnit.KG,
            estimate_method="median_7d",
            estimate_version="2026.1",
            confidence_score=Decimal("0.810"),
            input_summary={"sample_count": 5},
            observed_at=now - timedelta(hours=1),
        ),
    )

    tom_res = api_client.get(f"/api/v1/prices/products/{products['tomato'].id}/summary")
    assert tom_res.status_code == 200
    t_body = tom_res.json()
    assert t_body["overall_status"] == "fresh"
    assert t_body["latest_verified"]["price_minor"] == 3900
    assert t_body["latest_verified"]["verification_status"] == "verified"
    assert t_body["latest_estimate"]["price_minor"] == 4150
    assert t_body["latest_estimate"]["verification_status"] == "estimated"
    assert t_body["latest_estimate"]["estimate_method"] == "median_7d"
    assert t_body["total_observations"] == 2

    # 3. Rice: stale verified observation (>48h) -> overall_status == 'stale'
    db_session.add(
        PriceObservation(
            product_id=products["rice"].id,
            source_id=sources["manual"].id,
            verification_status=PriceVerificationStatus.VERIFIED.value,
            price_minor=520000,
            currency="INR",
            unit=ProduceUnit.QUINTAL.value,
            market_name="Ballari APMC",
            district="Ballari",
            state="Karnataka",
            observed_at=now - timedelta(hours=72),
            stale_after_hours=48,
            recorded_by_user_id=admin.id,
        )
    )
    db_session.commit()

    rice_res = api_client.get(
        f"/api/v1/prices/products/{products['rice'].id}/summary",
        params={"display_unit": "kg"},
    )
    assert rice_res.status_code == 200
    r_body = rice_res.json()
    assert r_body["overall_status"] == "stale"
    assert r_body["latest_verified"]["freshness_status"] == "stale"
    assert r_body["latest_verified"]["display_price_minor"] == 5200

    # 4. Mango: demo-only observation -> latest_verified MUST be None
    db_session.add(
        PriceObservation(
            product_id=products["mango"].id,
            source_id=sources["demo"].id,
            verification_status=PriceVerificationStatus.DEMO.value,
            price_minor=140000,
            currency="INR",
            unit=ProduceUnit.CRATE.value,
            market_name="Ratnagiri Yard",
            district="Ratnagiri",
            state="Maharashtra",
            observed_at=now - timedelta(hours=3),
            recorded_by_user_id=admin.id,
        )
    )
    db_session.commit()

    mango_res = api_client.get(f"/api/v1/prices/products/{products['mango'].id}/summary")
    assert mango_res.status_code == 200
    m_body = mango_res.json()
    assert m_body["latest_verified"] is None
    assert m_body["latest_unverified_or_demo"]["verification_status"] == "demo"
    assert "No verified market price is available" in m_body["availability_note"]

    # 5. Unknown product -> 404
    missing = api_client.get(f"/api/v1/prices/products/{uuid4()}/summary")
    assert missing.status_code == 404
