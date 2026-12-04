"""Crop identification request and provenance models.

Domain invariants:
- Every crop-ID submission belongs to an authenticated user (`user_id`), records
  explicit privacy/retention consent (`consent_accepted = true`), and stores a
  server-generated `storage_key` (never raw user filenames).
- Until a real model and evaluation dataset are approved, `is_fallback = true` and
  `processing_status` is `completed_demo`, `unavailable`, or `failed` — never claiming
  verified diagnosis or pest/disease treatment advice.
- Confidence scores, when present, are bounded in `[0.000, 1.000]`.
"""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CropIdentificationStatus(StrEnum):
    """Processing lifecycle status for a crop identification request."""

    PENDING = "pending"
    COMPLETED_DEMO = "completed_demo"
    COMPLETED_AI = "completed_ai"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


_VALID_STATUSES_SQL = ", ".join(f"'{s.value}'" for s in CropIdentificationStatus)
_VALID_MIME_SQL = "'image/jpeg', 'image/png', 'image/webp'"


class CropIdentificationRequest(Base):
    """Access-controlled crop image upload and inference provenance record."""

    __tablename__ = "crop_identification_requests"
    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="positive_file_size_bytes"),
        CheckConstraint("length(sha256_hex) = 64", name="valid_sha256_hex"),
        CheckConstraint(f"content_type IN ({_VALID_MIME_SQL})", name="valid_content_type"),
        CheckConstraint(
            f"processing_status IN ({_VALID_STATUSES_SQL})",
            name="valid_processing_status",
        ),
        CheckConstraint("consent_accepted = true", name="consent_must_be_accepted"),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="valid_confidence_score",
        ),
        Index("ix_crop_id_requests_user_created", "user_id", "created_at"),
        Index("ix_crop_id_requests_status_created", "processing_status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(120), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hex: Mapped[str] = mapped_column(String(64), nullable=False)
    consent_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=CropIdentificationStatus.PENDING.value,
        index=True,
    )
    is_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    provider_name: Mapped[str] = mapped_column(String(80), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    predicted_crop_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    disclaimer_text: Mapped[str] = mapped_column(Text, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_metadata: Mapped[dict[str, object]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
