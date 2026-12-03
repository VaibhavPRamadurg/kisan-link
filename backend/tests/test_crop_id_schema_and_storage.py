"""Schema constraint, image validation, and safe storage tests for Phase 4.1."""

from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.errors import AppError
from app.core.storage import LocalFileStorage, StoragePathError
from app.domains.auth.models import User, UserRole
from app.domains.crop_id.models import CropIdentificationRequest, CropIdentificationStatus
from app.domains.crop_id.validation import (
    detect_image_content_type,
    sanitize_original_filename,
    validate_crop_image,
)

JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBPVP8 \x18\x00\x00\x00"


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


def _create_farmer(db: Session) -> User:
    farmer = User(
        email=f"farmer.{uuid4().hex[:8]}@kisanlink.local",
        password_hash="argon2-placeholder-hash",
        role=UserRole.FARMER.value,
        is_active=True,
    )
    db.add(farmer)
    db.flush()
    return farmer


def test_crop_id_table_registered_on_metadata() -> None:
    assert "crop_identification_requests" in Base.metadata.tables


def test_crop_id_model_enforces_consent_size_status_and_confidence_constraints(
    db_session: Session,
) -> None:
    farmer = _create_farmer(db_session)
    valid_sha = "a" * 64

    # Consent = False must fail
    db_session.add(
        CropIdentificationRequest(
            user_id=farmer.id,
            storage_key=f"crop-id/{farmer.id}/{uuid4()}.jpg",
            original_filename="leaf.jpg",
            content_type="image/jpeg",
            file_size_bytes=1024,
            sha256_hex=valid_sha,
            consent_accepted=False,
            processing_status=CropIdentificationStatus.COMPLETED_DEMO.value,
            is_fallback=True,
            provider_name="demo_fallback",
            model_version="demo-0.1",
            disclaimer_text="Demo placeholder only.",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Confidence > 1 must fail
    farmer = _create_farmer(db_session)
    db_session.add(
        CropIdentificationRequest(
            user_id=farmer.id,
            storage_key=f"crop-id/{farmer.id}/{uuid4()}.jpg",
            original_filename="leaf.jpg",
            content_type="image/jpeg",
            file_size_bytes=1024,
            sha256_hex=valid_sha,
            consent_accepted=True,
            processing_status=CropIdentificationStatus.COMPLETED_DEMO.value,
            is_fallback=True,
            provider_name="demo_fallback",
            model_version="demo-0.1",
            confidence_score=Decimal("1.200"),
            disclaimer_text="Demo placeholder only.",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Valid demo request persists cleanly
    farmer = _create_farmer(db_session)
    req = CropIdentificationRequest(
        user_id=farmer.id,
        storage_key=f"crop-id/{farmer.id}/{uuid4()}.png",
        original_filename="tomato_crop.png",
        content_type="image/png",
        file_size_bytes=2048,
        sha256_hex=valid_sha,
        consent_accepted=True,
        processing_status=CropIdentificationStatus.COMPLETED_DEMO.value,
        is_fallback=True,
        provider_name="demo_fallback",
        model_version="demo-0.1",
        predicted_crop_label="Demo placeholder (no active model)",
        confidence_score=None,
        disclaimer_text="Demo placeholder only. Not a verified crop diagnosis.",
        raw_metadata={"demo_only": True},
    )
    db_session.add(req)
    db_session.commit()
    assert req.is_fallback is True
    assert req.processing_status == CropIdentificationStatus.COMPLETED_DEMO.value


def test_image_validation_detects_formats_and_rejects_spoofed_or_oversized() -> None:
    user_id = uuid4()

    assert detect_image_content_type(JPEG_BYTES) == "image/jpeg"
    assert detect_image_content_type(PNG_BYTES) == "image/png"
    assert detect_image_content_type(WEBP_BYTES) == "image/webp"
    assert detect_image_content_type(b"<html>not an image</html>") is None

    validated = validate_crop_image(
        PNG_BYTES,
        claimed_content_type="image/png",
        original_filename="../../evil path/My Tomato (1).png",
        user_id=user_id,
    )
    assert validated.content_type == "image/png"
    assert validated.extension == ".png"
    assert validated.file_size_bytes == len(PNG_BYTES)
    assert len(validated.sha256_hex) == 64
    assert validated.storage_key.startswith(f"crop-id/{user_id}/")
    assert validated.storage_key.endswith(".png")
    assert ".." not in validated.sanitized_filename
    assert "/" not in validated.sanitized_filename

    # Empty file -> 422
    with pytest.raises(AppError) as empty_exc:
        validate_crop_image(
            b"",
            claimed_content_type="image/jpeg",
            original_filename="empty.jpg",
            user_id=user_id,
        )
    assert empty_exc.value.status_code == 422

    # Oversized file -> 413
    with pytest.raises(AppError) as size_exc:
        validate_crop_image(
            JPEG_BYTES + b"\x00" * 1024,
            claimed_content_type="image/jpeg",
            original_filename="huge.jpg",
            user_id=user_id,
            max_bytes=512,
        )
    assert size_exc.value.status_code == 413

    # Spoofed MIME (PNG bytes claiming image/jpeg) -> 422
    with pytest.raises(AppError) as spoof_exc:
        validate_crop_image(
            PNG_BYTES,
            claimed_content_type="image/jpeg",
            original_filename="spoof.jpg",
            user_id=user_id,
        )
    assert spoof_exc.value.status_code == 422

    # Unsupported MIME -> 422
    with pytest.raises(AppError) as bad_mime_exc:
        validate_crop_image(
            b"<svg></svg>",
            claimed_content_type="image/svg+xml",
            original_filename="vector.svg",
            user_id=user_id,
        )
    assert bad_mime_exc.value.status_code == 422

    assert sanitize_original_filename(None, fallback_ext=".jpg") == "crop-upload.jpg"


def test_local_file_storage_roundtrip_and_path_traversal_protection(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    key = f"crop-id/{uuid4()}/sample.png"

    assert storage.exists(key) is False
    saved_key = storage.save_bytes(key, PNG_BYTES)
    assert saved_key == key
    assert storage.exists(key) is True
    assert storage.read_bytes(key) == PNG_BYTES

    storage.delete(key)
    assert storage.exists(key) is False

    for bad_key in ("../escape.png", "/etc/passwd", "a/../../escape.png", "a\\b.png", ""):
        with pytest.raises(StoragePathError):
            storage.save_bytes(bad_key, PNG_BYTES)
        with pytest.raises(StoragePathError):
            storage.read_bytes(bad_key)
