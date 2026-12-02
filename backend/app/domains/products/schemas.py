from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domains.products.models import (
    ListingAvailabilityStatus,
    ListingModerationStatus,
    ProduceUnit,
)


class MoneySchema(BaseModel):
    """Integer minor units paired with an ISO-4217 currency code."""

    amount_minor: int = Field(gt=0, description="Positive integer amount in minor currency units.")
    currency: str = Field(
        default="INR",
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
        description="Three-letter ISO-4217 currency code.",
    )


class QuantitySchema(BaseModel):
    """Explicit decimal quantity paired with a canonical produce unit."""

    amount: Decimal = Field(ge=Decimal("0"), max_digits=12, decimal_places=3)
    unit: ProduceUnit


class ProductResponse(BaseModel):
    """Read-only produce taxonomy item."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    category: str
    default_unit: ProduceUnit
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    """List envelope for active produce taxonomy entries."""

    items: list[ProductResponse]


class FarmerListingCreateRequest(BaseModel):
    """Payload for a farmer creating a new produce listing + initial stock."""

    product_id: UUID
    title: str = Field(min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    price_minor: int = Field(gt=0, description="Price in integer minor units (e.g. paise for INR).")
    currency: str = Field(default="INR", min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    unit: ProduceUnit
    available_quantity: Decimal = Field(ge=Decimal("0"), max_digits=12, decimal_places=3)
    quality_grade: str | None = Field(default=None, max_length=48)
    harvest_date: date | None = None
    location_label: str = Field(
        min_length=2,
        max_length=160,
        description="Coarse city/district/state label only. Never exact farm coordinates.",
    )
    availability_status: Literal["draft", "available"] = "available"


class FarmerListingUpdateRequest(BaseModel):
    """Partial update payload for a farmer's own listing."""

    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    price_minor: int | None = Field(default=None, gt=0)
    unit: ProduceUnit | None = None
    available_quantity: Decimal | None = Field(
        default=None, ge=Decimal("0"), max_digits=12, decimal_places=3
    )
    quality_grade: str | None = Field(default=None, max_length=48)
    harvest_date: date | None = None
    location_label: str | None = Field(default=None, min_length=2, max_length=160)
    availability_status: ListingAvailabilityStatus | None = None


class FarmerListingResponse(BaseModel):
    """Full owner view of a farmer's listing, including inventory and moderation status."""

    id: UUID
    farmer_id: UUID
    product_id: UUID
    product_slug: str
    product_name: str
    product_category: str
    title: str
    description: str | None
    price_minor: int
    currency: str
    unit: ProduceUnit
    available_quantity: Decimal
    reserved_quantity: Decimal
    quality_grade: str | None
    harvest_date: date | None
    availability_status: ListingAvailabilityStatus
    moderation_status: ListingModerationStatus
    moderation_reason: str | None
    location_label: str
    media_keys: list[str]
    created_at: datetime
    updated_at: datetime


class FarmerListingListResponse(BaseModel):
    """Cursor-paginated list of a farmer's own listings."""

    items: list[FarmerListingResponse]
    next_cursor: str | None


class PublicListingResponse(BaseModel):
    """Consumer-safe produce listing view.

    Privacy invariant: never includes farmer email, phone, street address, or exact coordinates.
    """

    id: UUID
    product_id: UUID
    product_slug: str
    product_name: str
    product_category: str
    title: str
    description: str | None
    price_minor: int
    currency: str
    unit: ProduceUnit
    available_quantity: Decimal
    quality_grade: str | None
    harvest_date: date | None
    location_label: str
    farmer_display_name: str
    media_keys: list[str]
    created_at: datetime
    updated_at: datetime


class PublicListingListResponse(BaseModel):
    """Cursor-paginated list of eligible public produce listings."""

    items: list[PublicListingResponse]
    next_cursor: str | None


AdminModerationAction = Literal["approve", "reject", "pause_by_admin"]


class AdminListingModerationRequest(BaseModel):
    """Admin moderation decision payload. Reason is required for reject and pause_by_admin."""

    action: AdminModerationAction
    reason: str | None = Field(default=None, max_length=500)


class AdminListingResponse(FarmerListingResponse):
    """Admin moderation view of a listing, adding farmer display name."""

    farmer_display_name: str


class AdminListingListResponse(BaseModel):
    """Cursor-paginated admin moderation queue."""

    items: list[AdminListingResponse]
    next_cursor: str | None
