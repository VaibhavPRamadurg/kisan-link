"""Tests for GeminiVisionCropProvider, config fallback, and completed_ai API (Phase 9B.1)."""

import json
from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.core.storage import LocalFileStorage
from app.domains.auth.models import User, UserRole
from app.domains.crop_id.models import CropIdentificationStatus
from app.domains.crop_id.providers import (
    GEMINI_AI_DISCLAIMER,
    GeminiVisionCropProvider,
    UnavailableCropProvider,
    get_default_crop_provider,
)
from app.domains.crop_id.router import get_crop_provider, get_storage_backend
from app.main import app

VALID_PNG = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    b"\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


class _FakeInteractions:
    def __init__(self, payload_text: str | None = None, *, raise_error: Exception | None = None):
        self._payload_text = payload_text
        self._raise_error = raise_error
        self.last_kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.last_kwargs = kwargs
        if self._raise_error is not None:
            raise self._raise_error
        return SimpleNamespace(output_text=self._payload_text)


class _FakeGenAIClient:
    def __init__(self, payload_text: str | None = None, *, raise_error: Exception | None = None):
        self.interactions = _FakeInteractions(payload_text, raise_error=raise_error)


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


def test_gemini_provider_returns_structured_completed_ai_and_opts_out_of_store() -> None:
    fake_json = json.dumps(
        {
            "is_crop_image": True,
            "crop_label": "Red Onion (Allium cepa)",
            "confidence_score": 0.9124,
            "visual_observations": [
                "Round reddish-purple outer skins visible.",
                "Clustered bulbs consistent with harvested red onions.",
            ],
        }
    )
    fake_client = _FakeGenAIClient(fake_json)
    provider = GeminiVisionCropProvider(
        api_key="test-key-not-used",
        model_version="gemini-4-hydrogen",
        client=fake_client,
    )

    result = provider.identify(
        image_bytes=VALID_PNG,
        content_type="image/png",
        original_filename="onion.png",
    )

    assert result.processing_status == CropIdentificationStatus.COMPLETED_AI
    assert result.is_fallback is False
    assert result.provider_name == "gemini_vision"
    assert result.model_version == "gemini-4-hydrogen"
    assert result.predicted_crop_label == "Red Onion (Allium cepa)"
    assert result.confidence_score == Decimal("0.912")
    assert result.disclaimer_text == GEMINI_AI_DISCLAIMER
    assert result.metadata["is_crop_image"] is True
    assert result.metadata["store_opted_out"] is True
    assert len(result.metadata["visual_observations"]) == 2  # type: ignore[arg-type]

    # Confirm privacy-first store=False and Interactions API input structure
    assert fake_client.interactions.last_kwargs["model"] == "gemini-4-hydrogen"
    assert fake_client.interactions.last_kwargs["store"] is False
    assert (
        fake_client.interactions.last_kwargs["response_format"]["mime_type"] == "application/json"
    )


def test_default_provider_falls_back_to_unavailable_when_gemini_key_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("CROP_ID_PROVIDER_MODE", "gemini_vision")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    try:
        provider = get_default_crop_provider()
        assert isinstance(provider, UnavailableCropProvider)
    finally:
        get_settings.cache_clear()


def test_default_provider_returns_gemini_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("CROP_ID_PROVIDER_MODE", "gemini_vision")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key-123456")
    monkeypatch.setenv("GEMINI_CROP_ID_MODEL", "gemini-4-hydrogen")
    try:
        provider = get_default_crop_provider()
        assert isinstance(provider, GeminiVisionCropProvider)
        assert provider.model_version == "gemini-4-hydrogen"
    finally:
        get_settings.cache_clear()


def test_crop_id_api_persists_completed_ai_and_handles_provider_failure(
    db_session: Session,
    tmp_path: Path,
) -> None:
    farmer = User(
        email="gemini-farmer@example.com",
        password_hash=hash_password("StrongPass123!"),
        role=UserRole.FARMER.value,
        is_active=True,
    )
    db_session.add(farmer)
    db_session.commit()
    db_session.refresh(farmer)
    headers = {
        "Authorization": f"Bearer {create_access_token(user_id=farmer.id, role=UserRole.FARMER)}"
    }

    fake_json = json.dumps(
        {
            "is_crop_image": True,
            "crop_label": "Tomato",
            "confidence_score": 0.875,
            "visual_observations": ["Glossy red skin visible."],
        }
    )
    storage = LocalFileStorage(tmp_path)

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_storage_backend] = lambda: storage
    app.dependency_overrides[get_crop_provider] = lambda: GeminiVisionCropProvider(
        api_key="test-key",
        model_version="gemini-4-hydrogen",
        client=_FakeGenAIClient(fake_json),
    )

    try:
        with TestClient(app) as client:
            res = client.post(
                "/api/v1/crop-identifications",
                headers=headers,
                data={"consent_accepted": "true"},
                files={"file": ("tomato.png", VALID_PNG, "image/png")},
            )
            assert res.status_code == 201
            body = res.json()
            assert body["processing_status"] == "completed_ai"
            assert body["is_fallback"] is False
            assert body["provider_name"] == "gemini_vision"
            assert body["model_version"] == "gemini-4-hydrogen"
            assert body["predicted_crop_label"] == "Tomato"
            assert body["confidence_score"] == "0.875"
            assert body["visual_observations"] == ["Glossy red skin visible."]
            assert "not a certified agronomic diagnosis" in body["disclaimer_text"]

            status_res = client.get(
                "/api/v1/crop-identifications/provider-status",
                headers=headers,
            )
            assert status_res.status_code == 200
            status_body = status_res.json()
            assert status_body["provider_name"] == "gemini_vision"
            assert status_body["model_version"] == "gemini-4-hydrogen"
            assert status_body["is_fallback"] is False
            assert "store=False" in status_body["mode_summary"]

            # Simulate upstream SDK failure -> cleanly stored as failed without leaking errors
            app.dependency_overrides[get_crop_provider] = lambda: GeminiVisionCropProvider(
                api_key="test-key",
                model_version="gemini-4-hydrogen",
                client=_FakeGenAIClient(raise_error=RuntimeError("network timeout")),
            )
            fail_res = client.post(
                "/api/v1/crop-identifications",
                headers=headers,
                data={"consent_accepted": "true"},
                files={"file": ("tomato2.png", VALID_PNG, "image/png")},
            )
            assert fail_res.status_code == 201
            fail_body = fail_res.json()
            assert fail_body["processing_status"] == "failed"
            assert fail_body["is_fallback"] is True
            assert fail_body["error_code"] == "PROVIDER_ERROR"
    finally:
        app.dependency_overrides.clear()
