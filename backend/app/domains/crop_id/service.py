"""Service layer for access-controlled Crop Identification submissions."""

import logging
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.pagination import decode_timestamp_cursor, encode_timestamp_cursor
from app.core.storage import FileStorageBackend
from app.domains.auth.models import User, UserRole
from app.domains.crop_id.models import CropIdentificationRequest, CropIdentificationStatus
from app.domains.crop_id.providers import (
    PROVIDER_ERROR_DISCLAIMER,
    CropInferenceProvider,
    CropInferenceResult,
)
from app.domains.crop_id.schemas import (
    CropIdentificationListResponse,
    CropIdentificationResponse,
)
from app.domains.crop_id.validation import validate_crop_image

logger = logging.getLogger("kisan_link.crop_id")


def submit_crop_identification(
    db: Session,
    *,
    actor: User,
    image_bytes: bytes,
    claimed_content_type: str | None,
    original_filename: str | None,
    consent_accepted: bool,
    storage: FileStorageBackend,
    provider: CropInferenceProvider,
) -> CropIdentificationResponse:
    """Validate upload, persist image safely, run pluggable provider, and audit."""
    if not consent_accepted:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Explicit consent is required before uploading a crop image.",
        )

    validated = validate_crop_image(
        image_bytes,
        claimed_content_type=claimed_content_type,
        original_filename=original_filename,
        user_id=actor.id,
        max_bytes=get_settings().crop_id_max_bytes,
    )

    storage.save_bytes(validated.storage_key, image_bytes)

    try:
        try:
            result = provider.identify(
                image_bytes=image_bytes,
                content_type=validated.content_type,
                original_filename=validated.sanitized_filename,
            )
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            logger.warning(
                "Crop identification provider failed (provider=%s, exc=%s, status=%s)",
                getattr(provider, "provider_name", "unknown"),
                type(exc).__name__,
                status_code,
            )
            if status_code in (402, 429):
                err_code = "PROVIDER_QUOTA_OR_BILLING"
                err_msg = (
                    "The AI vision provider rejected the request due to billing credits or "
                    "quota limits. Check your API project billing/tier settings."
                )
            elif status_code in (401, 403):
                err_code = "PROVIDER_AUTH_ERROR"
                err_msg = "The AI vision provider rejected the configured API key."
            else:
                err_code = "PROVIDER_ERROR"
                err_msg = "The crop identification provider encountered an unexpected error."

            result = CropInferenceResult(
                processing_status=CropIdentificationStatus.FAILED,
                is_fallback=True,
                provider_name=getattr(provider, "provider_name", "unknown"),
                model_version=getattr(provider, "model_version", "unknown"),
                predicted_crop_label=None,
                confidence_score=None,
                disclaimer_text=PROVIDER_ERROR_DISCLAIMER,
                error_code=err_code,
                error_message=err_msg,
                metadata={"failed": True, "upstream_status": status_code},
            )

        record = CropIdentificationRequest(
            user_id=actor.id,
            storage_key=validated.storage_key,
            original_filename=validated.sanitized_filename,
            content_type=validated.content_type,
            file_size_bytes=validated.file_size_bytes,
            sha256_hex=validated.sha256_hex,
            consent_accepted=True,
            processing_status=result.processing_status.value,
            is_fallback=result.is_fallback,
            provider_name=result.provider_name,
            model_version=result.model_version,
            predicted_crop_label=result.predicted_crop_label,
            confidence_score=result.confidence_score,
            disclaimer_text=result.disclaimer_text,
            error_code=result.error_code,
            error_message=result.error_message,
            raw_metadata=dict(result.metadata),
        )
        db.add(record)
        db.flush()

        record_audit_event(
            db,
            actor_id=actor.id,
            action="crop_identification.created",
            target_type="crop_identification_request",
            target_id=record.id,
            payload={
                "processing_status": record.processing_status,
                "is_fallback": record.is_fallback,
                "provider_name": record.provider_name,
                "model_version": record.model_version,
                "content_type": record.content_type,
                "file_size_bytes": record.file_size_bytes,
            },
        )
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        storage.delete(validated.storage_key)
        raise

    return CropIdentificationResponse.from_model(record)


def list_crop_identifications(
    db: Session,
    *,
    actor: User,
    limit: int = 20,
    cursor: str | None = None,
) -> CropIdentificationListResponse:
    """Return cursor-paginated crop-ID requests scoped to owner (or all for admin)."""
    stmt = select(CropIdentificationRequest)
    if actor.role != UserRole.ADMIN.value:
        stmt = stmt.where(CropIdentificationRequest.user_id == actor.id)

    if cursor is not None:
        cursor_created_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                CropIdentificationRequest.created_at < cursor_created_at,
                and_(
                    CropIdentificationRequest.created_at == cursor_created_at,
                    CropIdentificationRequest.id < cursor_id,
                ),
            )
        )

    stmt = stmt.order_by(
        CropIdentificationRequest.created_at.desc(),
        CropIdentificationRequest.id.desc(),
    ).limit(limit + 1)

    rows = list(db.scalars(stmt).all())
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    next_cursor = (
        encode_timestamp_cursor(
            created_at=page_rows[-1].created_at,
            item_id=page_rows[-1].id,
        )
        if has_more and page_rows
        else None
    )
    return CropIdentificationListResponse(
        items=[CropIdentificationResponse.from_model(item) for item in page_rows],
        next_cursor=next_cursor,
    )


def _get_authorized_record(
    db: Session,
    *,
    actor: User,
    request_id: UUID,
) -> CropIdentificationRequest:
    record = db.get(CropIdentificationRequest, request_id)
    if record is None:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Crop identification request not found.",
        )
    if actor.role != UserRole.ADMIN.value and record.user_id != actor.id:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Crop identification request not found.",
        )
    return record


def get_crop_identification(
    db: Session,
    *,
    actor: User,
    request_id: UUID,
) -> CropIdentificationResponse:
    """Return a single crop-ID record if owned by `actor` or if `actor` is an admin."""
    record = _get_authorized_record(db, actor=actor, request_id=request_id)
    return CropIdentificationResponse.from_model(record)


def get_crop_identification_image(
    db: Session,
    *,
    actor: User,
    request_id: UUID,
    storage: FileStorageBackend,
) -> tuple[bytes, str, str]:
    """Return `(image_bytes, content_type, original_filename)` after ownership check."""
    record = _get_authorized_record(db, actor=actor, request_id=request_id)
    try:
        data = storage.read_bytes(record.storage_key)
    except FileNotFoundError as exc:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Uploaded crop image is no longer available in storage.",
        ) from exc
    return data, record.content_type, record.original_filename
