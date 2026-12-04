"""Pydantic response schemas for Crop Identification."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.domains.crop_id.models import CropIdentificationRequest, CropIdentificationStatus


class CropIdentificationResponse(BaseModel):
    id: UUID
    user_id: UUID
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hex: str
    consent_accepted: bool
    processing_status: CropIdentificationStatus
    is_fallback: bool
    provider_name: str
    model_version: str
    predicted_crop_label: str | None
    confidence_score: Decimal | None
    visual_observations: list[str]
    disclaimer_text: str
    error_code: str | None
    error_message: str | None
    image_url: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, record: CropIdentificationRequest) -> "CropIdentificationResponse":
        raw_obs = record.raw_metadata.get("visual_observations") if record.raw_metadata else None
        observations = (
            [str(item) for item in raw_obs if isinstance(item, str) and item.strip()]
            if isinstance(raw_obs, list)
            else []
        )
        return cls(
            id=record.id,
            user_id=record.user_id,
            original_filename=record.original_filename,
            content_type=record.content_type,
            file_size_bytes=record.file_size_bytes,
            sha256_hex=record.sha256_hex,
            consent_accepted=record.consent_accepted,
            processing_status=CropIdentificationStatus(record.processing_status),
            is_fallback=record.is_fallback,
            provider_name=record.provider_name,
            model_version=record.model_version,
            predicted_crop_label=record.predicted_crop_label,
            confidence_score=record.confidence_score,
            visual_observations=observations,
            disclaimer_text=record.disclaimer_text,
            error_code=record.error_code,
            error_message=record.error_message,
            image_url=f"/api/v1/crop-identifications/{record.id}/image",
            created_at=record.created_at,
            updated_at=record.updated_at,
        )


class CropIdentificationListResponse(BaseModel):
    items: list[CropIdentificationResponse]
    next_cursor: str | None


class CropProviderStatusResponse(BaseModel):
    """Truthful disclosure of the currently active crop identification provider (no secrets)."""

    provider_name: str
    model_version: str
    is_fallback: bool
    mode_summary: str
