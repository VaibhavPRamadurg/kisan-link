"""Schema constraint, unit normalization, and freshness tests for Phase 3.1."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.domains.auth.models import User, UserRole
from app.domains.pricing.freshness import compute_age_hours, compute_freshness
from app.domains.pricing.models import (
    DEFAULT_STALE_AFTER_HOURS,
    PriceFreshnessStatus,
    PriceObservation,
    PriceSource,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.pricing.units import (
    UnitConversionError,
    can_convert_units,
    normalize_price_minor,
)
from app.domains.products.models import ProduceUnit, Product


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


def _seed_admin_product_source(db: Session) -> tuple[User, Product, PriceSource]:
    admin = User(
        email="admin.pricing@kisanlink.local",
        password_hash="argon2-placeholder-hash",
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    product = Product(
        slug="onion-red",
        name="Red Onion",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db.add_all([admin, product])
    db.flush()

    source = PriceSource(
        slug="belagavi-apmc-manual",
        name="Belagavi APMC Manual Bulletin",
        source_kind=PriceSourceKind.MANUAL.value,
        default_stale_after_hours=DEFAULT_STALE_AFTER_HOURS,
        created_by_user_id=admin.id,
    )
    db.add(source)
    db.flush()
    return admin, product, source


def test_pricing_tables_registered_on_metadata() -> None:
    tables = set(Base.metadata.tables.keys())
    assert {"price_sources", "price_observations"}.issubset(tables)


def test_price_source_rejects_invalid_kind_and_stale_window(db_session: Session) -> None:
    db_session.add(
        PriceSource(
            slug="bad-kind",
            name="Bad Kind Source",
            source_kind="scraped_unapproved",
            default_stale_after_hours=24,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    db_session.add(
        PriceSource(
            slug="zero-stale",
            name="Zero Stale Source",
            source_kind=PriceSourceKind.DEMO.value,
            default_stale_after_hours=0,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_price_observation_rejects_invalid_price_unit_status_and_confidence(
    db_session: Session,
) -> None:
    admin, product, source = _seed_admin_product_source(db_session)
    now = datetime.now(UTC)

    # Non-positive price_minor
    db_session.add(
        PriceObservation(
            product_id=product.id,
            source_id=source.id,
            verification_status=PriceVerificationStatus.VERIFIED.value,
            price_minor=0,
            currency="INR",
            unit=ProduceUnit.KG.value,
            market_name="Belagavi APMC",
            district="Belagavi",
            state="Karnataka",
            observed_at=now,
            recorded_by_user_id=admin.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Invalid unit
    admin, product, source = _seed_admin_product_source(db_session)
    db_session.add(
        PriceObservation(
            product_id=product.id,
            source_id=source.id,
            verification_status=PriceVerificationStatus.VERIFIED.value,
            price_minor=3200,
            currency="INR",
            unit="sack",
            market_name="Belagavi APMC",
            district="Belagavi",
            state="Karnataka",
            observed_at=now,
            recorded_by_user_id=admin.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Confidence score outside [0, 1]
    admin, product, source = _seed_admin_product_source(db_session)
    db_session.add(
        PriceObservation(
            product_id=product.id,
            source_id=source.id,
            verification_status=PriceVerificationStatus.ESTIMATED.value,
            price_minor=3200,
            currency="INR",
            unit=ProduceUnit.KG.value,
            market_name="Belagavi APMC",
            district="Belagavi",
            state="Karnataka",
            observed_at=now,
            estimate_method="median_7d",
            estimate_version="v1",
            confidence_score=Decimal("1.500"),
            input_summary={"observation_count": 3},
            recorded_by_user_id=admin.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_estimated_observation_requires_complete_provenance(db_session: Session) -> None:
    admin, product, source = _seed_admin_product_source(db_session)
    now = datetime.now(UTC)

    # Missing estimate_method / version / confidence / input_summary must fail
    db_session.add(
        PriceObservation(
            product_id=product.id,
            source_id=source.id,
            verification_status=PriceVerificationStatus.ESTIMATED.value,
            price_minor=3400,
            currency="INR",
            unit=ProduceUnit.KG.value,
            market_name="Belagavi APMC",
            district="Belagavi",
            state="Karnataka",
            observed_at=now,
            recorded_by_user_id=admin.id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Complete estimate provenance persists alongside a verified observation without overwriting it
    admin, product, source = _seed_admin_product_source(db_session)
    verified = PriceObservation(
        product_id=product.id,
        source_id=source.id,
        verification_status=PriceVerificationStatus.VERIFIED.value,
        price_minor=3200,
        currency="INR",
        unit=ProduceUnit.KG.value,
        market_name="Belagavi APMC",
        district="Belagavi",
        state="Karnataka",
        observed_at=now - timedelta(hours=6),
        recorded_by_user_id=admin.id,
    )
    estimated = PriceObservation(
        product_id=product.id,
        source_id=source.id,
        verification_status=PriceVerificationStatus.ESTIMATED.value,
        price_minor=3350,
        currency="INR",
        unit=ProduceUnit.KG.value,
        market_name="Belagavi APMC",
        district="Belagavi",
        state="Karnataka",
        observed_at=now,
        estimate_method="weighted_nearby_median",
        estimate_version="2026.1",
        confidence_score=Decimal("0.720"),
        input_summary={"window_days": 7, "sample_count": 4},
        recorded_by_user_id=admin.id,
    )
    db_session.add_all([verified, estimated])
    db_session.commit()

    assert verified.id != estimated.id
    assert verified.verification_status == PriceVerificationStatus.VERIFIED.value
    assert estimated.verification_status == PriceVerificationStatus.ESTIMATED.value
    assert estimated.confidence_score == Decimal("0.720")
    assert estimated.input_summary == {"window_days": 7, "sample_count": 4}


def test_unit_normalization_weight_conversions_and_rejections() -> None:
    assert can_convert_units(ProduceUnit.KG, ProduceUnit.QUINTAL) is True
    assert can_convert_units(ProduceUnit.QUINTAL, ProduceUnit.G) is True
    assert can_convert_units(ProduceUnit.CRATE, ProduceUnit.CRATE) is True
    assert can_convert_units(ProduceUnit.KG, ProduceUnit.CRATE) is False
    assert can_convert_units(ProduceUnit.BUNCH, ProduceUnit.KG) is False

    # ₹40.00/kg (4000 paise) -> ₹4,000.00/quintal (400000 paise)
    assert normalize_price_minor(4000, ProduceUnit.KG, ProduceUnit.QUINTAL) == 400000
    # ₹3,500.00/quintal (350000 paise) -> ₹35.00/kg (3500 paise)
    assert normalize_price_minor(350000, ProduceUnit.QUINTAL, ProduceUnit.KG) == 3500
    # ₹40.00/kg -> ₹0.04/g (4 paise)
    assert normalize_price_minor(4000, ProduceUnit.KG, ProduceUnit.G) == 4
    # Identity conversion works for count units
    assert normalize_price_minor(12000, ProduceUnit.CRATE, ProduceUnit.CRATE) == 12000

    with pytest.raises(UnitConversionError):
        normalize_price_minor(4000, ProduceUnit.KG, ProduceUnit.CRATE)

    with pytest.raises(UnitConversionError):
        normalize_price_minor(0, ProduceUnit.KG, ProduceUnit.KG)

    # Sub-paise rounding must raise instead of returning 0
    with pytest.raises(UnitConversionError):
        normalize_price_minor(10, ProduceUnit.KG, ProduceUnit.G)

    with pytest.raises(UnitConversionError):
        normalize_price_minor(4000, "invalid_unit", ProduceUnit.KG)


def test_freshness_calculation_handles_fresh_stale_unavailable_and_naive_dt() -> None:
    ref = datetime(2026, 12, 3, 12, 0, 0, tzinfo=UTC)

    assert compute_freshness(None, now=ref) == PriceFreshnessStatus.UNAVAILABLE
    assert (
        compute_freshness(ref - timedelta(hours=12), stale_after_hours=48, now=ref)
        == PriceFreshnessStatus.FRESH
    )
    # Exact boundary (48h) is still fresh; 48h + 1s is stale
    assert (
        compute_freshness(ref - timedelta(hours=48), stale_after_hours=48, now=ref)
        == PriceFreshnessStatus.FRESH
    )
    assert (
        compute_freshness(ref - timedelta(hours=48, seconds=1), stale_after_hours=48, now=ref)
        == PriceFreshnessStatus.STALE
    )
    # Custom tighter threshold (12h)
    assert (
        compute_freshness(ref - timedelta(hours=13), stale_after_hours=12, now=ref)
        == PriceFreshnessStatus.STALE
    )
    # Naive UTC timestamp (e.g. SQLite) is normalized safely
    naive_observed = datetime(2026, 12, 3, 6, 0, 0)
    assert compute_freshness(naive_observed, stale_after_hours=48, now=ref) == (
        PriceFreshnessStatus.FRESH
    )
    assert compute_age_hours(naive_observed, now=ref) == Decimal("6.00")

    with pytest.raises(ValueError):
        compute_freshness(ref, stale_after_hours=0, now=ref)
