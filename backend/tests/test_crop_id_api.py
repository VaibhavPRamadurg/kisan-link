"""Authenticated Crop-ID API, ownership, validation, and provider tests (Phase 4.2)."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import AuditEvent
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.core.storage import LocalFileStorage
from app.domains.auth.models import User, UserRole
from app.domains.crop_id.providers import (
    CropInferenceResult,
    DemoFallbackCropProvider,
    DeterministicFixtureCropProvider,
    UnavailableCropProvider,
)
from app.domains.crop_id.router import get_crop_provider, get_storage_backend
from app.main import app

PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"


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
def api_client(
    db_session: Session,
    tmp_path: Path,
) -> Generator[TestClient, None, None]:
    storage = LocalFileStorage(tmp_path / "uploads")

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_storage_backend] = lambda: storage
    app.dependency_overrides[get_crop_provider] = lambda: DemoFallbackCropProvider()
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


def test_unauthenticated_and_consumer_are_rejected(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, consumer_headers = _make_user(db_session, "consumer.crop@kisanlink.local", UserRole.CONSUMER)

    assert api_client.get("/api/v1/crop-identifications").status_code == 401
    assert (
        api_client.post(
            "/api/v1/crop-identifications",
            files={"file": ("crop.png", PNG_BYTES, "image/png")},
            data={"consent_accepted": "true"},
        ).status_code
        == 401
    )
    assert api_client.get("/api/v1/crop-identifications", headers=consumer_headers).status_code == (
        403
    )


def test_upload_validation_rejects_missing_consent_spoofed_and_oversized(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, farmer_headers = _make_user(db_session, "farmer.val@kisanlink.local", UserRole.FARMER)

    # Consent = false -> 422
    no_consent = api_client.post(
        "/api/v1/crop-identifications",
        headers=farmer_headers,
        files={"file": ("crop.png", PNG_BYTES, "image/png")},
        data={"consent_accepted": "false"},
    )
    assert no_consent.status_code == 422

    # Spoofed HTML bytes claiming image/png -> 422
    spoofed = api_client.post(
        "/api/v1/crop-identifications",
        headers=farmer_headers,
        files={"file": ("evil.png", b"<html>not-png</html>", "image/png")},
        data={"consent_accepted": "true"},
    )
    assert spoofed.status_code == 422

    # Oversized (> 5 MiB) -> 413
    oversized = api_client.post(
        "/api/v1/crop-identifications",
        headers=farmer_headers,
        files={"file": ("huge.jpg", JPEG_BYTES + b"\x00" * (5 * 1024 * 1024 + 10), "image/jpeg")},
        data={"consent_accepted": "true"},
    )
    assert oversized.status_code == 413


def test_farmer_demo_fallback_ownership_isolation_and_audit(
    db_session: Session,
    api_client: TestClient,
) -> None:
    farmer_a, headers_a = _make_user(db_session, "farmer.a@kisanlink.local", UserRole.FARMER)
    _, headers_b = _make_user(db_session, "farmer.b@kisanlink.local", UserRole.FARMER)
    _, admin_headers = _make_user(db_session, "admin.crop@kisanlink.local", UserRole.ADMIN)

    res = api_client.post(
        "/api/v1/crop-identifications",
        headers=headers_a,
        files={"file": ("tomato_leaf.png", PNG_BYTES, "image/png")},
        data={"consent_accepted": "true"},
    )
    assert res.status_code == 201
    body = res.json()
    req_id = body["id"]

    assert body["processing_status"] == "completed_demo"
    assert body["is_fallback"] is True
    assert body["provider_name"] == "demo_fallback"
    assert body["model_version"] == "demo-fallback-0.1"
    assert "Demo placeholder" in body["disclaimer_text"]
    assert "storage_key" not in body
    assert body["image_url"] == f"/api/v1/crop-identifications/{req_id}/image"

    # Owner can list, view detail, and download image
    list_a = api_client.get("/api/v1/crop-identifications", headers=headers_a)
    assert list_a.status_code == 200
    assert [item["id"] for item in list_a.json()["items"]] == [req_id]

    detail_a = api_client.get(f"/api/v1/crop-identifications/{req_id}", headers=headers_a)
    assert detail_a.status_code == 200

    img_a = api_client.get(f"/api/v1/crop-identifications/{req_id}/image", headers=headers_a)
    assert img_a.status_code == 200
    assert img_a.content == PNG_BYTES
    assert img_a.headers["content-type"] == "image/png"
    assert img_a.headers["x-content-type-options"] == "nosniff"

    # Another farmer is strictly isolated (empty list, 404 on detail & image)
    list_b = api_client.get("/api/v1/crop-identifications", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["items"] == []
    assert api_client.get(
        f"/api/v1/crop-identifications/{req_id}", headers=headers_b
    ).status_code == (404)
    assert (
        api_client.get(
            f"/api/v1/crop-identifications/{req_id}/image",
            headers=headers_b,
        ).status_code
        == 404
    )

    # Admin can inspect and download
    assert (
        api_client.get(f"/api/v1/crop-identifications/{req_id}", headers=admin_headers).status_code
        == 200
    )
    assert (
        api_client.get(
            f"/api/v1/crop-identifications/{req_id}/image",
            headers=admin_headers,
        ).status_code
        == 200
    )

    # Audit event recorded
    audit = db_session.scalar(
        select(AuditEvent).where(
            AuditEvent.actor_id == farmer_a.id,
            AuditEvent.action == "crop_identification.created",
        )
    )
    assert audit is not None
    assert audit.target_id == req_id


def test_pluggable_provider_unavailable_failure_and_fixture_modes(
    db_session: Session,
    api_client: TestClient,
) -> None:
    _, farmer_headers = _make_user(db_session, "farmer.prov@kisanlink.local", UserRole.FARMER)

    # 1. Unavailable provider
    app.dependency_overrides[get_crop_provider] = lambda: UnavailableCropProvider()
    res_unavail = api_client.post(
        "/api/v1/crop-identifications",
        headers=farmer_headers,
        files={"file": ("crop1.jpg", JPEG_BYTES, "image/jpeg")},
        data={"consent_accepted": "true"},
    )
    assert res_unavail.status_code == 201
    assert res_unavail.json()["processing_status"] == "unavailable"
    assert res_unavail.json()["is_fallback"] is True
    assert res_unavail.json()["predicted_crop_label"] is None

    # 2. Failing provider degrades gracefully to honest FAILED record
    class _BrokenProvider:
        provider_name = "broken_test_provider"
        model_version = "0.0.1"

        def identify(
            self,
            *,
            image_bytes: bytes,
            content_type: str,
            original_filename: str,
        ) -> CropInferenceResult:
            raise RuntimeError("Simulated inference crash")

    app.dependency_overrides[get_crop_provider] = lambda: _BrokenProvider()
    res_fail = api_client.post(
        "/api/v1/crop-identifications",
        headers=farmer_headers,
        files={"file": ("crop2.jpg", JPEG_BYTES, "image/jpeg")},
        data={"consent_accepted": "true"},
    )
    assert res_fail.status_code == 201
    f_body = res_fail.json()
    assert f_body["processing_status"] == "failed"
    assert f_body["is_fallback"] is True
    assert f_body["error_code"] == "PROVIDER_ERROR"
    assert "Simulated inference crash" not in (f_body["error_message"] or "")

    # 3. Deterministic test fixture provider
    app.dependency_overrides[get_crop_provider] = lambda: DeterministicFixtureCropProvider()
    res_fix = api_client.post(
        "/api/v1/crop-identifications",
        headers=farmer_headers,
        files={"file": ("crop3.png", PNG_BYTES, "image/png")},
        data={"consent_accepted": "true"},
    )
    assert res_fix.status_code == 201
    assert res_fix.json()["provider_name"] == "test_fixture"
    assert res_fix.json()["is_fallback"] is True
    assert res_fix.json()["predicted_crop_label"] == "Fixture Tomato (Test Only)"
