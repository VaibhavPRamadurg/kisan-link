from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.domains.auth.models import User, UserRole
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


def _seed_user(db: Session, email: str, role: UserRole) -> tuple[User, dict[str, str]]:
    user = User(
        email=email,
        password_hash=hash_password("ValidPass123!"),
        role=role.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    token = create_access_token(user_id=user.id, role=user.role)
    return user, {"Authorization": f"Bearer {token}"}


def _seed_product(db: Session, slug: str = "tomato") -> Product:
    product = Product(
        slug=slug,
        name="Tomato",
        category="Vegetables",
        default_unit=ProduceUnit.KG.value,
        is_active=True,
    )
    db.add(product)
    db.commit()
    return product


def test_farmer_listing_crud_pause_resume_and_audit(
    db_session: Session,
    api_client: TestClient,
) -> None:
    farmer, farmer_headers = _seed_user(db_session, "farmer1@kisanlink.local", UserRole.FARMER)
    product = _seed_product(db_session)

    create_res = api_client.post(
        "/api/v1/farmer/listings",
        headers=farmer_headers,
        json={
            "product_id": str(product.id),
            "title": "Fresh Belagavi Tomatoes",
            "description": "Harvested this morning",
            "price_minor": 4200,
            "currency": "INR",
            "unit": "kg",
            "available_quantity": "30.500",
            "quality_grade": "Grade A",
            "location_label": "Belagavi, Karnataka",
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    listing_id = created["id"]
    assert created["farmer_id"] == str(farmer.id)
    assert created["moderation_status"] == "pending_review"
    assert created["availability_status"] == "available"
    assert created["price_minor"] == 4200
    assert Decimal(created["available_quantity"]) == Decimal("30.500")

    # Update price, unit, and inventory quantity
    patch_res = api_client.patch(
        f"/api/v1/farmer/listings/{listing_id}",
        headers=farmer_headers,
        json={
            "price_minor": 4500,
            "unit": "crate",
            "available_quantity": "12.000",
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["price_minor"] == 4500
    assert updated["unit"] == "crate"
    assert Decimal(updated["available_quantity"]) == Decimal("12.000")

    # Pause -> conflict on double pause -> resume -> conflict on double resume
    pause_res = api_client.post(
        f"/api/v1/farmer/listings/{listing_id}/pause",
        headers=farmer_headers,
    )
    assert pause_res.status_code == 200
    assert pause_res.json()["availability_status"] == "paused"

    pause_again = api_client.post(
        f"/api/v1/farmer/listings/{listing_id}/pause",
        headers=farmer_headers,
    )
    assert pause_again.status_code == 409

    resume_res = api_client.post(
        f"/api/v1/farmer/listings/{listing_id}/resume",
        headers=farmer_headers,
    )
    assert resume_res.status_code == 200
    assert resume_res.json()["availability_status"] == "available"

    resume_again = api_client.post(
        f"/api/v1/farmer/listings/{listing_id}/resume",
        headers=farmer_headers,
    )
    assert resume_again.status_code == 409

    # Archive blocks subsequent edits
    archive_res = api_client.patch(
        f"/api/v1/farmer/listings/{listing_id}",
        headers=farmer_headers,
        json={"availability_status": "archived"},
    )
    assert archive_res.status_code == 200
    edit_archived = api_client.patch(
        f"/api/v1/farmer/listings/{listing_id}",
        headers=farmer_headers,
        json={"title": "Cannot edit archived"},
    )
    assert edit_archived.status_code == 409

    # Verify audit trail recorded every mutation
    actions = list(
        db_session.scalars(
            select(AuditEvent.action)
            .where(AuditEvent.target_id == listing_id)
            .order_by(AuditEvent.created_at.asc())
        ).all()
    )
    assert actions == [
        "listing.create",
        "listing.update",
        "listing.pause",
        "listing.resume",
        "listing.update",
    ]


def test_farmer_listing_ownership_and_role_boundaries(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, farmer_a_headers = _seed_user(db_session, "farmera@kisanlink.local", UserRole.FARMER)
    _, farmer_b_headers = _seed_user(db_session, "farmerb@kisanlink.local", UserRole.FARMER)
    _, consumer_headers = _seed_user(db_session, "consumer@kisanlink.local", UserRole.CONSUMER)
    _, admin_headers = _seed_user(db_session, "admin@kisanlink.local", UserRole.ADMIN)
    product = _seed_product(db_session, slug="onion")

    create_res = api_client.post(
        "/api/v1/farmer/listings",
        headers=farmer_a_headers,
        json={
            "product_id": str(product.id),
            "title": "Farmer A Onions",
            "price_minor": 3000,
            "currency": "INR",
            "unit": "kg",
            "available_quantity": "50.000",
            "location_label": "Hubballi, Karnataka",
        },
    )
    assert create_res.status_code == 201
    listing_id = create_res.json()["id"]

    # Other farmer gets 404 on detail/update/pause/resume and does not see it in list
    assert (
        api_client.get(
            f"/api/v1/farmer/listings/{listing_id}", headers=farmer_b_headers
        ).status_code
        == 404
    )
    assert (
        api_client.patch(
            f"/api/v1/farmer/listings/{listing_id}",
            headers=farmer_b_headers,
            json={"title": "Hijack"},
        ).status_code
        == 404
    )
    assert (
        api_client.post(
            f"/api/v1/farmer/listings/{listing_id}/pause", headers=farmer_b_headers
        ).status_code
        == 404
    )
    b_list = api_client.get("/api/v1/farmer/listings", headers=farmer_b_headers)
    assert b_list.status_code == 200
    assert b_list.json()["items"] == []

    # Consumer and admin get 403 on farmer-only routes; unauthenticated gets 401
    assert api_client.get("/api/v1/farmer/listings", headers=consumer_headers).status_code == 403
    assert api_client.get("/api/v1/farmer/listings", headers=admin_headers).status_code == 403
    assert api_client.get("/api/v1/farmer/listings").status_code == 401


def test_farmer_listing_validation_and_cursor_pagination(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, farmer_headers = _seed_user(db_session, "farmer.page@kisanlink.local", UserRole.FARMER)
    product = _seed_product(db_session, slug="potato")

    # Negative stock and zero price rejected with 422
    bad_stock = api_client.post(
        "/api/v1/farmer/listings",
        headers=farmer_headers,
        json={
            "product_id": str(product.id),
            "title": "Negative Stock Potato",
            "price_minor": 2500,
            "unit": "kg",
            "available_quantity": "-1.000",
            "location_label": "Dharwad, Karnataka",
        },
    )
    assert bad_stock.status_code == 422

    bad_price = api_client.post(
        "/api/v1/farmer/listings",
        headers=farmer_headers,
        json={
            "product_id": str(product.id),
            "title": "Zero Price Potato",
            "price_minor": 0,
            "unit": "kg",
            "available_quantity": "10.000",
            "location_label": "Dharwad, Karnataka",
        },
    )
    assert bad_price.status_code == 422

    # Create 3 valid listings and paginate with limit=2
    created_ids: list[str] = []
    for idx in range(3):
        res = api_client.post(
            "/api/v1/farmer/listings",
            headers=farmer_headers,
            json={
                "product_id": str(product.id),
                "title": f"Potato Lot {idx + 1}",
                "price_minor": 2000 + idx * 100,
                "unit": "kg",
                "available_quantity": "15.000",
                "location_label": "Dharwad, Karnataka",
            },
        )
        assert res.status_code == 201
        created_ids.append(res.json()["id"])

    page1 = api_client.get("/api/v1/farmer/listings", headers=farmer_headers, params={"limit": 2})
    assert page1.status_code == 200
    body1 = page1.json()
    assert len(body1["items"]) == 2
    assert body1["next_cursor"] is not None

    page2 = api_client.get(
        "/api/v1/farmer/listings",
        headers=farmer_headers,
        params={"limit": 2, "cursor": body1["next_cursor"]},
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert len(body2["items"]) == 1
    assert body2["next_cursor"] is None

    returned_ids = [item["id"] for item in body1["items"]] + [item["id"] for item in body2["items"]]
    assert set(returned_ids) == set(created_ids)

    # Malformed cursor returns 422
    bad_cursor = api_client.get(
        "/api/v1/farmer/listings",
        headers=farmer_headers,
        params={"cursor": "not-a-valid-cursor"},
    )
    assert bad_cursor.status_code == 422
