"""Authenticated, access-controlled REST routes for Crop Identification (Phase 4.2)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.storage import FileStorageBackend, get_default_storage
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.crop_id.providers import CropInferenceProvider, get_default_crop_provider
from app.domains.crop_id.schemas import (
    CropIdentificationListResponse,
    CropIdentificationResponse,
    CropProviderStatusResponse,
)
from app.domains.crop_id.service import (
    get_crop_identification,
    get_crop_identification_image,
    list_crop_identifications,
    submit_crop_identification,
)

router = APIRouter(prefix="/crop-identifications", tags=["crop-id"])


def get_storage_backend() -> FileStorageBackend:
    """FastAPI dependency returning the configured file storage backend."""
    return get_default_storage()


def get_crop_provider() -> CropInferenceProvider:
    """FastAPI dependency returning the configured crop inference provider."""
    return get_default_crop_provider()


@router.post(
    "",
    response_model=CropIdentificationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a crop image for identification (demo/pluggable provider)",
    description=(
        "Validates an uploaded JPEG, PNG, or WebP image (max 5 MiB), stores it behind "
        "owner-scoped access controls, invokes the configured `CropInferenceProvider`, "
        "and returns a provenance-complete record. Requires explicit `consent_accepted=true`."
    ),
)
async def create_crop_identification(
    file: Annotated[UploadFile, File(description="Crop image (JPEG, PNG, or WebP, max 5 MiB)")],
    consent_accepted: Annotated[
        bool,
        Form(description="Explicit user consent to upload and store this crop image."),
    ],
    actor: Annotated[User, Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorageBackend, Depends(get_storage_backend)],
    provider: Annotated[CropInferenceProvider, Depends(get_crop_provider)],
) -> CropIdentificationResponse:
    max_bytes = get_settings().crop_id_max_bytes
    # Read at most max_bytes + 1 so oversized payloads never exhaust memory.
    image_bytes = await file.read(max_bytes + 1)
    if len(image_bytes) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise AppError(
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            message=f"Image exceeds the maximum allowed size of {max_mb:.1f} MiB.",
        )

    return submit_crop_identification(
        db,
        actor=actor,
        image_bytes=image_bytes,
        claimed_content_type=file.content_type,
        original_filename=file.filename,
        consent_accepted=consent_accepted,
        storage=storage,
        provider=provider,
    )


@router.get(
    "",
    response_model=CropIdentificationListResponse,
    summary="List own crop identification submissions (admins see all)",
)
def get_crop_identifications(
    actor: Annotated[User, Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> CropIdentificationListResponse:
    return list_crop_identifications(db, actor=actor, limit=limit, cursor=cursor)


@router.get(
    "/provider-status",
    response_model=CropProviderStatusResponse,
    summary="Inspect the currently active crop identification provider mode (no secrets)",
)
def get_crop_provider_status(
    _actor: Annotated[User, Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))],
    provider: Annotated[CropInferenceProvider, Depends(get_crop_provider)],
) -> CropProviderStatusResponse:
    if provider.provider_name == "gemini_vision":
        return CropProviderStatusResponse(
            provider_name=provider.provider_name,
            model_version=provider.model_version,
            is_fallback=False,
            mode_summary=(
                f"Gemini multimodal vision ({provider.model_version}) is active for visual crop "
                "suggestions (unverified; not a pest/disease diagnosis). Images are processed with "
                "store=False."
            ),
        )
    if provider.provider_name == "unavailable":
        return CropProviderStatusResponse(
            provider_name=provider.provider_name,
            model_version=provider.model_version,
            is_fallback=True,
            mode_summary="Crop identification is currently unavailable because no model is active.",
        )
    return CropProviderStatusResponse(
        provider_name=provider.provider_name,
        model_version=provider.model_version,
        is_fallback=True,
        mode_summary=(
            "Demo placeholder mode is active. Outputs are clearly labelled demo placeholders and "
            "not a trained model or verified diagnosis."
        ),
    )


@router.get(
    "/{request_id}",
    response_model=CropIdentificationResponse,
    summary="Get a single crop identification record (owner or admin only)",
)
def get_crop_identification_detail(
    request_id: UUID,
    actor: Annotated[User, Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> CropIdentificationResponse:
    return get_crop_identification(db, actor=actor, request_id=request_id)


@router.get(
    "/{request_id}/image",
    summary="Download the uploaded crop image (owner or admin only)",
    responses={200: {"content": {"image/jpeg": {}, "image/png": {}, "image/webp": {}}}},
)
def download_crop_identification_image(
    request_id: UUID,
    actor: Annotated[User, Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[FileStorageBackend, Depends(get_storage_backend)],
) -> Response:
    data, content_type, _filename = get_crop_identification_image(
        db,
        actor=actor,
        request_id=request_id,
        storage=storage,
    )
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
