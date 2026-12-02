"""Admin price ingestion RBAC, provenance, audit, and demo-seed tests (Phase 3.2)."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
from app.domains.pricing.models import (
    PriceObservation,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.products.models import ProduceUnit, Product
from app.main import app
from app.scripts.seed_dev import seed_demo_prices, seed_demo_products, seed_demo_users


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


def _make_product(db: Session, slug: str = "tomato") -> Product:
    product = Product(
        slug=slug,
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def test_non_admins_are_rejected_on_admin_pricing_endpoints(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, farmer_headers = _make_user(db_session, "farmer@kisanlink.local", UserRole.FARMER)
    _, consumer_headers = _make_user(db_session, "consumer@kisanlink.local", UserRole.CONSUMER)

    # Unauthenticated -> 401
    assert api_client.get("/api/v1/admin/price-sources").status_code == 401
    assert api_client.post("/api/v1/admin/price-sources", json={}).status_code == 401
    assert api_client.post("/api/v1/admin/price-observations", json={}).status_code == 401

    # Farmer & Consumer -> 403
    for headers in (farmer_headers, consumer_headers):
        assert api_client.get("/api/v1/admin/price-sources", headers=headers).status_code == 403
        assert (
            api_client.post(
                "/api/v1/admin/price-sources",
                headers=headers,
                json={
                    "slug": "unauth-source",
                    "name": "Unauthorized Source",
                    "source_kind": "manual",
                },
            ).status_code
            == 403
        )


def test_admin_creates_source_and_append_only_observations_with_audit(
    db_session: Session,
    api_client: TestClient,
) -> None:
    admin, admin_headers = _make_user(db_session, "admin@kisanlink.local", UserRole.ADMIN)
    product = _make_product(db_session)

    # 1. Create manual source
    src_res = api_client.post(
        "/api/v1/admin/price-sources",
        headers=admin_headers,
        json={
            "slug": "belagavi-apmc-manual",
            "name": "Belagavi APMC Manual Bulletin",
            "source_kind": PriceSourceKind.MANUAL.value,
            "default_stale_after_hours": 48,
        },
    )
    assert src_res.status_code == 201
    source_id = src_res.json()["id"]

    # Duplicate slug -> 409
    dup_res = api_client.post(
        "/api/v1/admin/price-sources",
        headers=admin_headers,
        json={
            "slug": "belagavi-apmc-manual",
            "name": "Duplicate",
            "source_kind": PriceSourceKind.MANUAL.value,
        },
    )
    assert dup_res.status_code == 409

    # List sources
    list_res = api_client.get("/api/v1/admin/price-sources", headers=admin_headers)
    assert list_res.status_code == 200
    assert [s["slug"] for s in list_res.json()["items"]] == ["belagavi-apmc-manual"]

    # 2. Record a verified observation (fresh)
    now = datetime.now(UTC)
    verified_res = api_client.post(
        "/api/v1/admin/price-observations",
        headers=admin_headers,
        json={
            "product_id": str(product.id),
            "source_id": source_id,
            "verification_status": PriceVerificationStatus.VERIFIED.value,
            "price_minor": 4200,
            "currency": "INR",
            "unit": ProduceUnit.KG.value,
            "market_name": "Belagavi APMC",
            "district": "Belagavi",
            "state": "Karnataka",
            "observed_at": (now - timedelta(hours=3)).isoformat(),
        },
    )
    assert verified_res.status_code == 201
    v_body = verified_res.json()
    assert v_body["verification_status"] == "verified"
    assert v_body["freshness_status"] == "fresh"
    assert v_body["source_slug"] == "belagavi-apmc-manual"

    # 3. Record an estimated observation (stale: 60h old > 48h) — must NOT overwrite verified
    est_src_res = api_client.post(
        "/api/v1/admin/price-sources",
        headers=admin_headers,
        json={
            "slug": "median-estimator",
            "name": "7-Day Median Estimator",
            "source_kind": PriceSourceKind.ESTIMATED.value,
            "default_stale_after_hours": 48,
        },
    )
    assert est_src_res.status_code == 201
    est_source_id = est_src_res.json()["id"]

    est_res = api_client.post(
        "/api/v1/admin/price-observations",
        headers=admin_headers,
        json={
            "product_id": str(product.id),
            "source_id": est_source_id,
            "verification_status": PriceVerificationStatus.ESTIMATED.value,
            "price_minor": 4450,
            "currency": "INR",
            "unit": ProduceUnit.KG.value,
            "market_name": "Belagavi APMC",
            "district": "Belagavi",
            "state": "Karnataka",
            "observed_at": (now - timedelta(hours=60)).isoformat(),
            "estimate_method": "median_7d",
            "estimate_version": "1.0",
            "confidence_score": "0.750",
            "input_summary": {"sample_count": 4},
        },
    )
    assert est_res.status_code == 201
    e_body = est_res.json()
    assert e_body["verification_status"] == "estimated"
    assert e_body["freshness_status"] == "stale"

    # Both rows coexist in DB
    all_obs = list(db_session.scalars(select(PriceObservation)).all())
    assert len(all_obs) == 2
    assert {o.verification_status for o in all_obs} == {"verified", "estimated"}

    # Audit events recorded for both sources + both observations
    audit_actions = list(
        db_session.scalars(
            select(AuditEvent.action)
            .where(AuditEvent.actor_id == admin.id)
            .order_by(AuditEvent.created_at.asc())
        ).all()
    )
    assert audit_actions.count("price_source.created") == 2
    assert audit_actions.count("price_observation.created") == 2


def test_truthfulness_guards_reject_mislabelled_demo_estimated_and_future_observations(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, admin_headers = _make_user(db_session, "admin.guard@kisanlink.local", UserRole.ADMIN)
    product = _make_product(db_session, slug="onion-red")
    now = datetime.now(UTC)

    demo_src = api_client.post(
        "/api/v1/admin/price-sources",
        headers=admin_headers,
        json={
            "slug": "demo-source",
            "name": "Demo Source",
            "source_kind": PriceSourceKind.DEMO.value,
        },
    ).json()

    est_src = api_client.post(
        "/api/v1/admin/price-sources",
        headers=admin_headers,
        json={
            "slug": "est-source",
            "name": "Estimated Source",
            "source_kind": PriceSourceKind.ESTIMATED.value,
        },
    ).json()

    # Demo source claiming verified -> 422
    res_demo_verified = api_client.post(
        "/api/v1/admin/price-observations",
        headers=admin_headers,
        json={
            "product_id": str(product.id),
            "source_id": demo_src["id"],
            "verification_status": PriceVerificationStatus.VERIFIED.value,
            "price_minor": 3000,
            "unit": ProduceUnit.KG.value,
            "market_name": "Hubballi APMC",
            "district": "Dharwad",
            "state": "Karnataka",
            "observed_at": now.isoformat(),
        },
    )
    assert res_demo_verified.status_code == 422

    # Estimated source claiming verified -> 422
    res_est_verified = api_client.post(
        "/api/v1/admin/price-observations",
        headers=admin_headers,
        json={
            "product_id": str(product.id),
            "source_id": est_src["id"],
            "verification_status": PriceVerificationStatus.VERIFIED.value,
            "price_minor": 3000,
            "unit": ProduceUnit.KG.value,
            "market_name": "Hubballi APMC",
            "district": "Dharwad",
            "state": "Karnataka",
            "observed_at": now.isoformat(),
        },
    )
    assert res_est_verified.status_code == 422

    # Estimated observation missing provenance fields -> 422
    res_missing_prov = api_client.post(
        "/api/v1/admin/price-observations",
        headers=admin_headers,
        json={
            "product_id": str(product.id),
            "source_id": est_src["id"],
            "verification_status": PriceVerificationStatus.ESTIMATED.value,
            "price_minor": 3000,
            "unit": ProduceUnit.KG.value,
            "market_name": "Hubballi APMC",
            "district": "Dharwad",
            "state": "Karnataka",
            "observed_at": now.isoformat(),
        },
    )
    assert res_missing_prov.status_code == 422

    # Future observed_at -> 422
    res_future = api_client.post(
        "/api/v1/admin/price-observations",
        headers=admin_headers,
        json={
            "product_id": str(product.id),
            "source_id": demo_src["id"],
            "verification_status": PriceVerificationStatus.DEMO.value,
            "price_minor": 3000,
            "unit": ProduceUnit.KG.value,
            "market_name": "Hubballi APMC",
            "district": "Dharwad",
            "state": "Karnataka",
            "observed_at": (now + timedelta(hours=2)).isoformat(),
        },
    )
    assert res_future.status_code == 422


def test_seed_demo_prices_refuses_production_and_never_seeds_verified(
    db_session: Session,
) -> None:
    with pytest.raises(RuntimeError, match="APP_ENV=production"):
        seed_demo_prices(db_session, app_env="production")

    seed_demo_users(db_session, app_env="development")
    seed_demo_products(db_session, app_env="development")

    sources_1, obs_count_1 = seed_demo_prices(db_session, app_env="development")
    assert len(sources_1) == 2
    assert obs_count_1 == 5

    # Idempotent second run
    sources_2, obs_count_2 = seed_demo_prices(db_session, app_env="development")
    assert sources_2 == []
    assert obs_count_2 == 0

    # Never seeds fake verified observations
    statuses = set(db_session.scalars(select(PriceObservation.verification_status)).all())
    assert PriceVerificationStatus.VERIFIED.value not in statuses
    assert statuses == {
        PriceVerificationStatus.DEMO.value,
        PriceVerificationStatus.ESTIMATED.value,
    }
