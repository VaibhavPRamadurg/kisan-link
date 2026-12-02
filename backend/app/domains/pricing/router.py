"""API routes for Price Intelligence (Phase 3.2: Admin ingestion)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.pricing.schemas import (
    PriceObservationCreateRequest,
    PriceObservationResponse,
    PriceSourceCreateRequest,
    PriceSourceListResponse,
    PriceSourceResponse,
)
from app.domains.pricing.service import (
    create_price_observation,
    create_price_source,
    list_price_sources,
)

router = APIRouter(tags=["pricing"])


@router.post(
    "/admin/price-sources",
    response_model=PriceSourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a price source (Admin only)",
    description=(
        "Register an approved, manual, estimated, or demo market price source. "
        "Recorded in the immutable audit log."
    ),
)
def admin_create_price_source(
    payload: PriceSourceCreateRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> PriceSourceResponse:
    source = create_price_source(db, actor=admin_user, payload=payload)
    return PriceSourceResponse.model_validate(source)


@router.get(
    "/admin/price-sources",
    response_model=PriceSourceListResponse,
    summary="List registered price sources (Admin only)",
)
def admin_list_price_sources(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    active_only: bool = Query(default=False),
) -> PriceSourceListResponse:
    sources = list_price_sources(db, active_only=active_only)
    return PriceSourceListResponse(
        items=[PriceSourceResponse.model_validate(item) for item in sources]
    )


@router.post(
    "/admin/price-observations",
    response_model=PriceObservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a provenance-backed price observation (Admin only)",
    description=(
        "Append a market price observation or clearly labelled estimate/demo entry. "
        "Estimates require method, version, confidence score, and input summary, and "
        "never overwrite verified observations. Every ingestion writes an AuditEvent."
    ),
)
def admin_create_price_observation(
    payload: PriceObservationCreateRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> PriceObservationResponse:
    return create_price_observation(db, actor=admin_user, payload=payload)
