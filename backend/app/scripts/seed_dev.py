"""Idempotent non-production seeder for local demo farmer, consumer, and admin accounts.

Safety invariant: refuses to run when APP_ENV == "production".
"""

import os
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.domains.auth.models import User, UserRole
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


def main() -> None:
    with SessionLocal() as db:
        created_users = seed_demo_users(db)
        created_products = seed_demo_products(db)
    if created_users:
        print(f"Seeded demo accounts: {', '.join(created_users)}")
    else:
        print("Demo accounts already exist; nothing to do.")
    if created_products:
        print(f"Seeded demo products: {', '.join(created_products)}")
    else:
        print("Demo products already exist; nothing to do.")


if __name__ == "__main__":
    main()
