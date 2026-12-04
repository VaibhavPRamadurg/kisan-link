"""API routes for Price Intelligence (Admin ingestion + Farmer/Consumer read views)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.pricing.agmarknet import (
    AGMARKNET_ATTRIBUTION_URL,
    AGMARKNET_SOURCE_NAME,
    AgmarknetFetcher,
    get_default_agmarknet_fetcher,
    sync_agmarknet_observations,
)
from app.domains.pricing.models import PriceVerificationStatus
from app.domains.pricing.schemas import (
    AgmarknetStatusResponse,
    AgmarknetSyncRequest,
    AgmarknetSyncResponse,
    PriceObservationCreateRequest,
    PriceObservationListResponse,
    PriceObservationResponse,
    PriceSourceCreateRequest,
    PriceSourceListResponse,
    PriceSourceResponse,
    ProductPriceSummaryResponse,
)
from app.domains.pricing.service import (
    create_price_observation,
    create_price_source,
    get_product_price_summary,
    list_price_observations,
    list_price_sources,
)
from app.domains.products.models import ProduceUnit

router = APIRouter(tags=["pricing"])


@router.get(
    "/prices",
    response_model=PriceObservationListResponse,
    summary="List market price observations with provenance",
    description=(
        "Cursor-paginated list of market price observations and clearly labelled estimates/demo "
        "entries. Supports filtering by produce item, location, and verification status, plus "
        "optional exact weight-unit normalization via `display_unit`."
    ),
)
def get_price_observations(
    db: Annotated[Session, Depends(get_db)],
    product_id: Annotated[UUID | None, Query()] = None,
    market_name: Annotated[str | None, Query(max_length=160)] = None,
    district: Annotated[str | None, Query(max_length=120)] = None,
    state: Annotated[str | None, Query(max_length=120)] = None,
    verification_status: Annotated[PriceVerificationStatus | None, Query()] = None,
    display_unit: Annotated[ProduceUnit | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> PriceObservationListResponse:
    return list_price_observations(
        db,
        product_id=product_id,
        market_name=market_name,
        district=district,
        state=state,
        verification_status=verification_status,
        display_unit=display_unit,
        limit=limit,
        cursor=cursor,
    )


@router.get(
    "/prices/products/{product_id}/summary",
    response_model=ProductPriceSummaryResponse,
    summary="Get provenance-separated price summary for a produce item",
    description=(
        "Returns the latest verified observation, latest estimate (never overwriting verified "
        "data), and latest unverified/demo observation, or an honest `unavailable` state when "
        "no observations exist."
    ),
)
def get_product_price_summary_route(
    product_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    district: Annotated[str | None, Query(max_length=120)] = None,
    state: Annotated[str | None, Query(max_length=120)] = None,
    display_unit: Annotated[ProduceUnit | None, Query()] = None,
) -> ProductPriceSummaryResponse:
    return get_product_price_summary(
        db,
        product_id=product_id,
        district=district,
        state=state,
        display_unit=display_unit,
    )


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


def get_agmarknet_fetcher() -> AgmarknetFetcher:
    """FastAPI dependency returning the live Agmarknet fetcher (overridable in tests)."""
    return get_default_agmarknet_fetcher()


@router.get(
    "/admin/pricing/agmarknet-status",
    response_model=AgmarknetStatusResponse,
    summary="Check whether official Agmarknet (data.gov.in) sync is configured (Admin only)",
)
def admin_get_agmarknet_status(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
) -> AgmarknetStatusResponse:
    settings = get_settings()
    return AgmarknetStatusResponse(
        is_configured=bool((settings.data_gov_in_api_key or "").strip()),
        resource_id=settings.agmarknet_resource_id,
        source_name=AGMARKNET_SOURCE_NAME,
        attribution_url=AGMARKNET_ATTRIBUTION_URL,
    )


@router.post(
    "/admin/pricing/sync-agmarknet",
    response_model=AgmarknetSyncResponse,
    summary="Sync daily verified mandi prices from Agmarknet / data.gov.in (Admin only, audited)",
)
def admin_sync_agmarknet(
    payload: AgmarknetSyncRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    fetcher: Annotated[AgmarknetFetcher, Depends(get_agmarknet_fetcher)],
) -> AgmarknetSyncResponse:
    return sync_agmarknet_observations(db, actor=admin_user, payload=payload, fetcher=fetcher)
