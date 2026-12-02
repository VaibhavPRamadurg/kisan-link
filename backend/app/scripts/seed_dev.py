"""Idempotent non-production seeder for local demo farmer, consumer, and admin accounts.

Safety invariant: refuses to run when APP_ENV == "production".
"""

import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
from app.domains.pricing.models import (
    DEFAULT_STALE_AFTER_HOURS,
    PriceObservation,
    PriceSource,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.products.models import ProduceUnit, Product
from app.domains.users.models import Address, Profile


@dataclass(frozen=True)
class DemoAccountSpec:
    email: str
    role: UserRole
    full_name: str
    farm_name: str | None = None
    address_label: str | None = None
    line1: str | None = None
    city: str | None = None
    district: str | None = None
    state: str | None = None
    postal_code: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None


DEMO_ACCOUNTS: tuple[DemoAccountSpec, ...] = (
    DemoAccountSpec(
        email="farmer.demo@kisanlink.local",
        role=UserRole.FARMER,
        full_name="Asha Patil (Demo Farmer)",
        farm_name="Green Valley Demo Farm",
        address_label="Main Farm (Demo)",
        line1="Survey 42, River Road",
        city="Belagavi",
        district="Belagavi",
        state="Karnataka",
        postal_code="590001",
        latitude=Decimal("15.849700"),
        longitude=Decimal("74.497700"),
    ),
    DemoAccountSpec(
        email="consumer.demo@kisanlink.local",
        role=UserRole.CONSUMER,
        full_name="Ravi Deshmukh (Demo Consumer)",
        address_label="Home (Demo)",
        line1="18 Station Road",
        city="Belagavi",
        district="Belagavi",
        state="Karnataka",
        postal_code="590002",
        latitude=Decimal("15.862600"),
        longitude=Decimal("74.508500"),
    ),
    DemoAccountSpec(
        email="admin.demo@kisanlink.local",
        role=UserRole.ADMIN,
        full_name="Platform Admin (Demo)",
    ),
)


def seed_demo_users(
    db: Session,
    *,
    app_env: str | None = None,
    demo_password: str | None = None,
) -> list[str]:
    """Seed demo users idempotently. Strictly refuses to run in production."""
    resolved_env = app_env if app_env is not None else get_settings().app_env
    if resolved_env == "production":
        raise RuntimeError("Refusing to seed demo accounts when APP_ENV=production.")

    password = demo_password or os.environ.get("DEV_SEED_PASSWORD") or "DemoPass123!"
    created_emails: list[str] = []

    for spec in DEMO_ACCOUNTS:
        existing = db.scalar(select(User).where(User.email == spec.email))
        if existing is not None:
            continue

        user = User(
            email=spec.email,
            password_hash=hash_password(password),
            role=spec.role.value,
            is_active=True,
        )
        db.add(user)
        db.flush()

        db.add(
            Profile(
                user_id=user.id,
                full_name=spec.full_name,
                farm_name=spec.farm_name,
            )
        )

        if spec.address_label and spec.line1 and spec.city and spec.district and spec.state:
            db.add(
                Address(
                    user_id=user.id,
                    label=spec.address_label,
                    line1=spec.line1,
                    city=spec.city,
                    district=spec.district,
                    state=spec.state,
                    postal_code=spec.postal_code or "590001",
                    latitude=spec.latitude,
                    longitude=spec.longitude,
                    is_default=True,
                )
            )
        created_emails.append(spec.email)

    db.commit()
    return created_emails


@dataclass(frozen=True)
class DemoProductSpec:
    slug: str
    name: str
    category: str
    default_unit: ProduceUnit


DEMO_PRODUCTS: tuple[DemoProductSpec, ...] = (
    DemoProductSpec("tomato", "Tomato", "Vegetables", ProduceUnit.KG),
    DemoProductSpec("onion-red", "Red Onion", "Vegetables", ProduceUnit.KG),
    DemoProductSpec("potato", "Potato", "Vegetables", ProduceUnit.KG),
    DemoProductSpec("spinach", "Spinach (Palak)", "Vegetables", ProduceUnit.BUNCH),
    DemoProductSpec("coriander", "Fresh Coriander", "Spices & Herbs", ProduceUnit.BUNCH),
    DemoProductSpec("green-chilli", "Green Chilli", "Spices & Herbs", ProduceUnit.KG),
    DemoProductSpec("banana-yelakki", "Yelakki Banana", "Fruits", ProduceUnit.KG),
    DemoProductSpec("mango-alphonso", "Alphonso Mango", "Fruits", ProduceUnit.CRATE),
    DemoProductSpec(
        "rice-sona-masoori",
        "Sona Masoori Rice",
        "Grains & Pulses",
        ProduceUnit.QUINTAL,
    ),
    DemoProductSpec("tur-dal", "Tur Dal (Pigeon Pea)", "Grains & Pulses", ProduceUnit.KG),
)


def seed_demo_products(
    db: Session,
    *,
    app_env: str | None = None,
) -> list[str]:
    """Seed canonical produce taxonomy items idempotently. Refuses to run in production."""
    resolved_env = app_env if app_env is not None else get_settings().app_env
    if resolved_env == "production":
        raise RuntimeError("Refusing to seed demo products when APP_ENV=production.")

    created_slugs: list[str] = []
    for spec in DEMO_PRODUCTS:
        existing = db.scalar(select(Product).where(Product.slug == spec.slug))
        if existing is not None:
            continue

        db.add(
            Product(
                slug=spec.slug,
                name=spec.name,
                category=spec.category,
                default_unit=spec.default_unit.value,
                is_active=True,
            )
        )
        created_slugs.append(spec.slug)

    db.commit()
    return created_slugs


@dataclass(frozen=True)
class DemoPriceSourceSpec:
    slug: str
    name: str
    source_kind: PriceSourceKind
    description: str
    default_stale_after_hours: int = DEFAULT_STALE_AFTER_HOURS


@dataclass(frozen=True)
class DemoPriceObservationSpec:
    product_slug: str
    source_slug: str
    verification_status: PriceVerificationStatus
    price_minor: int
    unit: ProduceUnit
    market_name: str
    district: str
    state: str
    age_hours: int
    stale_after_hours: int = DEFAULT_STALE_AFTER_HOURS
    estimate_method: str | None = None
    estimate_version: str | None = None
    confidence_score: Decimal | None = None
    input_summary: dict[str, Any] | None = None
    notes: str | None = None


DEMO_PRICE_SOURCES: tuple[DemoPriceSourceSpec, ...] = (
    DemoPriceSourceSpec(
        slug="demo-mandi-bulletin",
        name="Demo APMC Mandi Bulletin (Sample Data)",
        source_kind=PriceSourceKind.DEMO,
        description=(
            "Clearly labelled sample market prices for local development only. "
            "Not a live or verified government market feed."
        ),
        default_stale_after_hours=48,
    ),
    DemoPriceSourceSpec(
        slug="demo-local-estimator",
        name="Demo 7-Day Median Estimator (Sample Data)",
        source_kind=PriceSourceKind.ESTIMATED,
        description=(
            "Clearly labelled sample estimate source for local development. "
            "Demonstrates estimate provenance without replacing verified prices."
        ),
        default_stale_after_hours=48,
    ),
)

DEMO_PRICE_OBSERVATIONS: tuple[DemoPriceObservationSpec, ...] = (
    DemoPriceObservationSpec(
        product_slug="tomato",
        source_slug="demo-mandi-bulletin",
        verification_status=PriceVerificationStatus.DEMO,
        price_minor=3800,
        unit=ProduceUnit.KG,
        market_name="Belagavi APMC Yard (Demo)",
        district="Belagavi",
        state="Karnataka",
        age_hours=6,
        notes="Sample fresh demo observation for local testing.",
    ),
    DemoPriceObservationSpec(
        product_slug="tomato",
        source_slug="demo-local-estimator",
        verification_status=PriceVerificationStatus.ESTIMATED,
        price_minor=4100,
        unit=ProduceUnit.KG,
        market_name="Belagavi APMC Yard (Demo)",
        district="Belagavi",
        state="Karnataka",
        age_hours=4,
        estimate_method="sample_7d_median",
        estimate_version="demo-0.1",
        confidence_score=Decimal("0.680"),
        input_summary={"window_days": 7, "sample_count": 3, "demo_only": True},
        notes="Sample estimated price with explicit provenance.",
    ),
    DemoPriceObservationSpec(
        product_slug="onion-red",
        source_slug="demo-mandi-bulletin",
        verification_status=PriceVerificationStatus.DEMO,
        price_minor=3200,
        unit=ProduceUnit.KG,
        market_name="Hubballi APMC Yard (Demo)",
        district="Dharwad",
        state="Karnataka",
        age_hours=10,
        notes="Sample fresh demo observation for local testing.",
    ),
    DemoPriceObservationSpec(
        product_slug="potato",
        source_slug="demo-mandi-bulletin",
        verification_status=PriceVerificationStatus.DEMO,
        price_minor=2900,
        unit=ProduceUnit.KG,
        market_name="Belagavi APMC Yard (Demo)",
        district="Belagavi",
        state="Karnataka",
        age_hours=72,
        stale_after_hours=48,
        notes="Intentionally older than 48h to demonstrate honest Stale status.",
    ),
    DemoPriceObservationSpec(
        product_slug="rice-sona-masoori",
        source_slug="demo-mandi-bulletin",
        verification_status=PriceVerificationStatus.DEMO,
        price_minor=540000,
        unit=ProduceUnit.QUINTAL,
        market_name="Ballari APMC Yard (Demo)",
        district="Ballari",
        state="Karnataka",
        age_hours=8,
        notes="Sample quintal-priced demo observation to exercise unit normalization.",
    ),
)


def seed_demo_prices(
    db: Session,
    *,
    app_env: str | None = None,
) -> tuple[list[str], int]:
    """Seed clearly labelled demo/estimated price sources & observations idempotently.

    Safety invariant: refuses to run in production and never seeds fake `verified` prices.
    """
    resolved_env = app_env if app_env is not None else get_settings().app_env
    if resolved_env == "production":
        raise RuntimeError("Refusing to seed demo prices when APP_ENV=production.")

    admin = db.scalar(select(User).where(User.email == "admin.demo@kisanlink.local"))
    created_source_slugs: list[str] = []
    sources_by_slug: dict[str, PriceSource] = {}

    for source_spec in DEMO_PRICE_SOURCES:
        existing_source = db.scalar(select(PriceSource).where(PriceSource.slug == source_spec.slug))
        if existing_source is not None:
            sources_by_slug[source_spec.slug] = existing_source
            continue

        source = PriceSource(
            slug=source_spec.slug,
            name=source_spec.name,
            source_kind=source_spec.source_kind.value,
            description=source_spec.description,
            default_stale_after_hours=source_spec.default_stale_after_hours,
            is_active=True,
            created_by_user_id=admin.id if admin is not None else None,
        )
        db.add(source)
        db.flush()
        sources_by_slug[source_spec.slug] = source
        created_source_slugs.append(source_spec.slug)

    now = datetime.now(UTC)
    created_observations = 0

    for obs_spec in DEMO_PRICE_OBSERVATIONS:
        product = db.scalar(select(Product).where(Product.slug == obs_spec.product_slug))
        obs_source = sources_by_slug.get(obs_spec.source_slug)
        if product is None or obs_source is None:
            continue

        existing_obs = db.scalar(
            select(PriceObservation).where(
                PriceObservation.product_id == product.id,
                PriceObservation.source_id == obs_source.id,
                PriceObservation.market_name == obs_spec.market_name,
                PriceObservation.verification_status == obs_spec.verification_status.value,
            )
        )
        if existing_obs is not None:
            continue

        db.add(
            PriceObservation(
                product_id=product.id,
                source_id=obs_source.id,
                verification_status=obs_spec.verification_status.value,
                price_minor=obs_spec.price_minor,
                currency="INR",
                unit=obs_spec.unit.value,
                market_name=obs_spec.market_name,
                district=obs_spec.district,
                state=obs_spec.state,
                observed_at=now - timedelta(hours=obs_spec.age_hours),
                stale_after_hours=obs_spec.stale_after_hours,
                estimate_method=obs_spec.estimate_method,
                estimate_version=obs_spec.estimate_version,
                confidence_score=obs_spec.confidence_score,
                input_summary=obs_spec.input_summary,
                notes=obs_spec.notes,
                recorded_by_user_id=admin.id if admin is not None else None,
            )
        )
        created_observations += 1

    db.commit()
    return created_source_slugs, created_observations


def main() -> None:
    with SessionLocal() as db:
        created_users = seed_demo_users(db)
        created_products = seed_demo_products(db)
        created_sources, created_observations = seed_demo_prices(db)
    if created_users:
        print(f"Seeded demo accounts: {', '.join(created_users)}")
    else:
        print("Demo accounts already exist; nothing to do.")
    if created_products:
        print(f"Seeded demo products: {', '.join(created_products)}")
    else:
        print("Demo products already exist; nothing to do.")
    if created_sources or created_observations:
        print(
            f"Seeded demo price sources ({len(created_sources)}) and "
            f"observations ({created_observations})."
        )
    else:
        print("Demo price sources and observations already exist; nothing to do.")


if __name__ == "__main__":
    main()
