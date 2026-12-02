from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.products.models import (
    ListingAvailabilityStatus,
    ListingModerationStatus,
    ProduceUnit,
)
from app.domains.products.schemas import (
    AdminListingListResponse,
    AdminListingModerationRequest,
    AdminListingResponse,
    FarmerListingCreateRequest,
    FarmerListingListResponse,
    FarmerListingResponse,
    FarmerListingUpdateRequest,
    ProductListResponse,
    ProductResponse,
    PublicListingListResponse,
    PublicListingResponse,
)
from app.domains.products.service import (
    create_farmer_listing,
    get_farmer_listing,
    get_public_listing,
    list_active_products,
    list_admin_listings,
    list_farmer_listings,
    list_public_listings,
    moderate_listing,
    pause_farmer_listing,
    resume_farmer_listing,
    update_farmer_listing,
)

router = APIRouter(tags=["products"])

_require_farmer = require_roles(UserRole.FARMER)
_require_admin = require_roles(UserRole.ADMIN)


@router.get(
    "/products",
    response_model=ProductListResponse,
    summary="List active produce taxonomy entries",
    description=(
        "Returns the canonical produce taxonomy (vegetables, fruits, grains, pulses, spices) "
        "used to classify farmer listings. Optionally filter by exact category."
    ),
)
def get_products(
    db: Annotated[Session, Depends(get_db)],
    category: Annotated[
        str | None,
        Query(
            max_length=64,
            description="Optional exact category filter (e.g. Vegetables, Fruits).",
        ),
    ] = None,
) -> ProductListResponse:
    products = list_active_products(db, category=category)
    return ProductListResponse(
        items=[ProductResponse.model_validate(product) for product in products]
    )


@router.post(
    "/farmer/listings",
    response_model=FarmerListingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a farmer produce listing",
    description=(
        "Creates a produce listing and its initial inventory atomically for the authenticated "
        "farmer. New listings always start in pending_review moderation status."
    ),
)
def post_farmer_listing(
    payload: FarmerListingCreateRequest,
    current_user: Annotated[User, Depends(_require_farmer)],
    db: Annotated[Session, Depends(get_db)],
) -> FarmerListingResponse:
    return create_farmer_listing(db, farmer_id=current_user.id, payload=payload)


@router.get(
    "/farmer/listings",
    response_model=FarmerListingListResponse,
    summary="List the authenticated farmer's own listings",
    description="Cursor-paginated list of all listings owned by the signed-in farmer.",
)
def get_farmer_listings(
    current_user: Annotated[User, Depends(_require_farmer)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
    availability_status: Annotated[ListingAvailabilityStatus | None, Query()] = None,
    moderation_status: Annotated[ListingModerationStatus | None, Query()] = None,
) -> FarmerListingListResponse:
    return list_farmer_listings(
        db,
        farmer_id=current_user.id,
        limit=limit,
        cursor=cursor,
        availability_status=availability_status,
        moderation_status=moderation_status,
    )


@router.get(
    "/farmer/listings/{listing_id}",
    response_model=FarmerListingResponse,
    summary="Get a single listing owned by the authenticated farmer",
)
def get_farmer_listing_detail(
    listing_id: UUID,
    current_user: Annotated[User, Depends(_require_farmer)],
    db: Annotated[Session, Depends(get_db)],
) -> FarmerListingResponse:
    return get_farmer_listing(db, farmer_id=current_user.id, listing_id=listing_id)


@router.patch(
    "/farmer/listings/{listing_id}",
    response_model=FarmerListingResponse,
    summary="Update a farmer's own listing or inventory",
)
def patch_farmer_listing(
    listing_id: UUID,
    payload: FarmerListingUpdateRequest,
    current_user: Annotated[User, Depends(_require_farmer)],
    db: Annotated[Session, Depends(get_db)],
) -> FarmerListingResponse:
    return update_farmer_listing(
        db,
        farmer_id=current_user.id,
        listing_id=listing_id,
        payload=payload,
    )


@router.post(
    "/farmer/listings/{listing_id}/pause",
    response_model=FarmerListingResponse,
    summary="Pause a farmer's own listing",
)
def post_pause_farmer_listing(
    listing_id: UUID,
    current_user: Annotated[User, Depends(_require_farmer)],
    db: Annotated[Session, Depends(get_db)],
) -> FarmerListingResponse:
    return pause_farmer_listing(db, farmer_id=current_user.id, listing_id=listing_id)


@router.post(
    "/farmer/listings/{listing_id}/resume",
    response_model=FarmerListingResponse,
    summary="Resume a paused or draft farmer listing",
)
def post_resume_farmer_listing(
    listing_id: UUID,
    current_user: Annotated[User, Depends(_require_farmer)],
    db: Annotated[Session, Depends(get_db)],
) -> FarmerListingResponse:
    return resume_farmer_listing(db, farmer_id=current_user.id, listing_id=listing_id)


@router.get(
    "/listings",
    response_model=PublicListingListResponse,
    summary="Browse eligible produce listings",
    description=(
        "Cursor-paginated consumer catalog returning only approved, available listings with "
        "positive stock. Never exposes private farmer contact details or exact farm coordinates."
    ),
)
def get_public_listings(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
    product_id: Annotated[UUID | None, Query()] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    unit: Annotated[ProduceUnit | None, Query()] = None,
    min_price_minor: Annotated[int | None, Query(ge=1)] = None,
    max_price_minor: Annotated[int | None, Query(ge=1)] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    sort: Annotated[str, Query()] = "-created_at",
) -> PublicListingListResponse:
    return list_public_listings(
        db,
        limit=limit,
        cursor=cursor,
        product_id=product_id,
        category=category,
        unit=unit,
        min_price_minor=min_price_minor,
        max_price_minor=max_price_minor,
        q=q,
        sort=sort,
    )


@router.get(
    "/listings/{listing_id}",
    response_model=PublicListingResponse,
    summary="Get a consumer-safe produce listing detail",
    description="Returns 404 if the listing does not exist or is not approved/available/in-stock.",
)
def get_public_listing_detail(
    listing_id: UUID,
    db: Annotated[Session, Depends(get_db)],
) -> PublicListingResponse:
    return get_public_listing(db, listing_id=listing_id)


@router.get(
    "/admin/listings",
    response_model=AdminListingListResponse,
    summary="List produce listings for admin moderation",
    description="Admin-only cursor-paginated moderation queue filterable by moderation status.",
)
def get_admin_listings(
    _admin_user: Annotated[User, Depends(_require_admin)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query()] = None,
    moderation_status: Annotated[ListingModerationStatus | None, Query()] = None,
    availability_status: Annotated[ListingAvailabilityStatus | None, Query()] = None,
) -> AdminListingListResponse:
    return list_admin_listings(
        db,
        limit=limit,
        cursor=cursor,
        moderation_status=moderation_status,
        availability_status=availability_status,
    )


@router.post(
    "/admin/listings/{listing_id}/moderate",
    response_model=AdminListingResponse,
    summary="Approve, reject, or pause a produce listing",
    description=(
        "Admin-only audited moderation transition. Requires a non-empty reason for reject "
        "and pause_by_admin actions."
    ),
)
def post_moderate_listing(
    listing_id: UUID,
    payload: AdminListingModerationRequest,
    admin_user: Annotated[User, Depends(_require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> AdminListingResponse:
    return moderate_listing(
        db,
        admin_id=admin_user.id,
        listing_id=listing_id,
        payload=payload,
    )
