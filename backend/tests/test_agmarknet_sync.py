"""Tests for Official Agmarknet (data.gov.in) Mandi Price Sync (Phase 10A.1)."""

from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
from app.domains.pricing.agmarknet import (
    AgmarknetRecord,
    parse_arrival_date_utc,
    quintal_inr_to_paise,
)
from app.domains.pricing.models import PriceObservation, PriceVerificationStatus
from app.domains.pricing.router import get_agmarknet_fetcher
from app.domains.products.models import ProduceUnit, Product
from app.main import app


class _FakeAgmarknetFetcher:
    def __init__(self, records: list[AgmarknetRecord]) -> None:
        self._records = records
        self.last_query: dict[str, object] = {}

    def fetch_records(
        self,
        *,
        state: str | None = None,
        district: str | None = None,
        commodity: str | None = None,
        limit: int = 100,
    ) -> list[AgmarknetRecord]:
        self.last_query = {
            "state": state,
            "district": district,
            "commodity": commodity,
            "limit": limit,
        }
        return list(self._records)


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


def test_agmarknet_date_and_money_parsing() -> None:
    dt = parse_arrival_date_utc("05/12/2026")
    assert dt is not None
    assert (dt.year, dt.month, dt.day, dt.hour, dt.minute) == (2026, 12, 5, 6, 30)
    assert quintal_inr_to_paise(Decimal("2450")) == 245000
    assert quintal_inr_to_paise(Decimal("2450.50")) == 245050


def test_admin_sync_agmarknet_ingests_verified_deduplicates_and_enforces_rbac(
    db_session: Session,
) -> None:
    _, admin_headers = _make_user(db_session, "admin-agm@example.com", UserRole.ADMIN)
    _, farmer_headers = _make_user(db_session, "farmer-agm@example.com", UserRole.FARMER)

    tomato = Product(
        slug="tomato",
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    onion = Product(
        slug="onion-red",
        name="Red Onion",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db_session.add_all([tomato, onion])
    db_session.commit()

    sample_rows = [
        AgmarknetRecord(
            state="Maharashtra",
            district="Nashik",
            market="Lasalgaon",
            commodity="Onion",
            variety="Red",
            grade="FAQ",
            arrival_date="05/12/2026",
            min_price_qtl=Decimal("1800"),
            max_price_qtl=Decimal("2600"),
            modal_price_qtl=Decimal("2200"),
        ),
        AgmarknetRecord(
            state="Karnataka",
            district="Belgaum",
            market="Belgaum APMC",
            commodity="Tomato",
            variety="Hybrid",
            grade="FAQ",
            arrival_date="05/12/2026",
            min_price_qtl=Decimal("2000"),
            max_price_qtl=Decimal("3200"),
            modal_price_qtl=Decimal("2600"),
        ),
        AgmarknetRecord(
            state="Karnataka",
            district="Belgaum",
            market="Belgaum APMC",
            commodity="Dragon Fruit Exotic",
            variety=None,
            grade=None,
            arrival_date="05/12/2026",
            min_price_qtl=Decimal("5000"),
            max_price_qtl=Decimal("7000"),
            modal_price_qtl=Decimal("6000"),
        ),
    ]
    fake_fetcher = _FakeAgmarknetFetcher(sample_rows)

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_agmarknet_fetcher] = lambda: fake_fetcher

    try:
        with TestClient(app) as client:
            # Non-admin blocked
            assert (
                client.post(
                    "/api/v1/admin/pricing/sync-agmarknet",
                    headers=farmer_headers,
                    json={"limit": 50},
                ).status_code
                == 403
            )

            # First sync inserts 2 verified observations, reports 1 unmatched commodity
            res = client.post(
                "/api/v1/admin/pricing/sync-agmarknet",
                headers=admin_headers,
                json={"state": "Karnataka", "limit": 50},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["fetched_records"] == 3
            assert body["matched_records"] == 2
            assert body["inserted_observations"] == 2
            assert body["skipped_duplicates"] == 0
            assert body["unmatched_commodities"] == ["Dragon Fruit Exotic"]
            assert fake_fetcher.last_query["state"] == "Karnataka"

            # Stored observations are VERIFIED with exact quintal paise & min/max metadata
            rows = list(db_session.scalars(select(PriceObservation)).all())
            assert len(rows) == 2
            assert all(
                r.verification_status == PriceVerificationStatus.VERIFIED.value for r in rows
            )
            assert all(r.unit == ProduceUnit.QUINTAL.value for r in rows)

            # Querying summary with display_unit=kg normalizes ₹2600/qtl -> ₹26.00/kg (2600 paise)
            summary_res = client.get(
                f"/api/v1/prices/products/{tomato.id}/summary",
                params={"display_unit": "kg"},
            )
            assert summary_res.status_code == 200
            latest_ver = summary_res.json()["latest_verified"]
            assert latest_ver is not None
            assert latest_ver["price_minor"] == 260000
            assert latest_ver["display_price_minor"] == 2600
            assert latest_ver["display_unit"] == "kg"
            assert latest_ver["input_summary"]["min_price_inr_qtl"] == "2000"
            assert latest_ver["input_summary"]["max_price_inr_qtl"] == "3200"

            # Second identical sync is 100% idempotent (0 inserted, 2 duplicates skipped)
            res2 = client.post(
                "/api/v1/admin/pricing/sync-agmarknet",
                headers=admin_headers,
                json={"limit": 50},
            )
            assert res2.status_code == 200
            assert res2.json()["inserted_observations"] == 0
            assert res2.json()["skipped_duplicates"] == 2

            # Audit trail recorded
            audits = list(
                db_session.scalars(
                    select(AuditEvent).where(AuditEvent.action == "pricing.agmarknet.synced")
                ).all()
            )
            assert len(audits) == 2
    finally:
        app.dependency_overrides.clear()


def test_agmarknet_status_and_missing_key_returns_503(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, admin_headers = _make_user(db_session, "admin-nokey@example.com", UserRole.ADMIN)
    get_settings.cache_clear()
    monkeypatch.setenv("DATA_GOV_IN_API_KEY", "")

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as client:
            status_res = client.get(
                "/api/v1/admin/pricing/agmarknet-status",
                headers=admin_headers,
            )
            assert status_res.status_code == 200
            assert status_res.json()["is_configured"] is False

            sync_res = client.post(
                "/api/v1/admin/pricing/sync-agmarknet",
                headers=admin_headers,
                json={"limit": 10},
            )
            assert sync_res.status_code == 503
            assert sync_res.json()["error"]["code"] == "AGMARKNET_NOT_CONFIGURED"
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
