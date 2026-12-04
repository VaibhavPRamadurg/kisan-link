"""Pydantic request and response schemas for the Price Intelligence domain."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domains.pricing.models import (
    DEFAULT_STALE_AFTER_HOURS,
    PriceFreshnessStatus,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.products.models import ProduceUnit


class PriceSourceCreateRequest(BaseModel):
    slug: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9][a-z0-9-]{1,78}[a-z0-9]$",
        description="URL-safe unique identifier (lowercase letters, digits, hyphens).",
    )
    name: str = Field(min_length=2, max_length=160)
    source_kind: PriceSourceKind
    description: str | None = Field(default=None, max_length=1000)
    attribution_url: str | None = Field(default=None, max_length=500)
    default_stale_after_hours: int = Field(
        default=DEFAULT_STALE_AFTER_HOURS,
        gt=0,
        le=720,
    )

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("name", "description", "attribution_url")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class PriceSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    source_kind: PriceSourceKind
    description: str | None
    attribution_url: str | None
    default_stale_after_hours: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PriceSourceListResponse(BaseModel):
    items: list[PriceSourceResponse]


class PriceObservationCreateRequest(BaseModel):
    product_id: UUID
    source_id: UUID
    verification_status: PriceVerificationStatus
    price_minor: int = Field(
        gt=0,
        description="Strictly positive price in minor currency units (e.g. paise for INR).",
    )
    currency: str = Field(default="INR", min_length=3, max_length=3)
    unit: ProduceUnit
    market_name: str = Field(min_length=2, max_length=160)
    district: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    observed_at: datetime
    stale_after_hours: int | None = Field(default=None, gt=0, le=720)
    estimate_method: str | None = Field(default=None, min_length=2, max_length=120)
    estimate_version: str | None = Field(default=None, min_length=1, max_length=64)
    confidence_score: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        le=Decimal("1"),
    )
    input_summary: dict[str, Any] | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("currency must be a 3-letter ISO-4217 code")
        return cleaned

    @field_validator(
        "market_name",
        "district",
        "state",
        "estimate_method",
        "estimate_version",
        "notes",
    )
    @classmethod
    def strip_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("observed_at")
    @classmethod
    def validate_observed_at(cls, value: datetime) -> datetime:
        normalized = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        if normalized > datetime.now(UTC) + timedelta(minutes=5):
            raise ValueError("observed_at cannot be in the future")
        return normalized

    @model_validator(mode="after")
    def validate_estimate_provenance(self) -> "PriceObservationCreateRequest":
        if self.verification_status == PriceVerificationStatus.ESTIMATED:
            if (
                not self.estimate_method
                or not self.estimate_version
                or self.confidence_score is None
                or not self.input_summary
            ):
                raise ValueError(
                    "Estimated observations require estimate_method, estimate_version, "
                    "confidence_score, and a non-empty input_summary."
                )
        return self


class PriceObservationResponse(BaseModel):
    id: UUID
    product_id: UUID
    product_slug: str
    product_name: str
    source_id: UUID
    source_slug: str
    source_name: str
    source_kind: PriceSourceKind
    verification_status: PriceVerificationStatus
    freshness_status: PriceFreshnessStatus
    age_hours: Decimal
    price_minor: int
    currency: str
    unit: ProduceUnit
    display_price_minor: int | None = None
    display_unit: ProduceUnit | None = None
    market_name: str
    district: str
    state: str
    observed_at: datetime
    stale_after_hours: int
    estimate_method: str | None
    estimate_version: str | None
    confidence_score: Decimal | None
    input_summary: dict[str, Any] | None
    notes: str | None
    created_at: datetime


class PriceObservationListResponse(BaseModel):
    items: list[PriceObservationResponse]
    next_cursor: str | None


class ProductPriceSummaryResponse(BaseModel):
    product_id: UUID
    product_slug: str
    product_name: str
    default_unit: ProduceUnit
    overall_status: PriceFreshnessStatus
    availability_note: str
    latest_verified: PriceObservationResponse | None
    latest_estimate: PriceObservationResponse | None
    latest_unverified_or_demo: PriceObservationResponse | None
    total_observations: int


class AgmarknetStatusResponse(BaseModel):
    """Reports whether live Agmarknet (data.gov.in) sync is configured (never exposes API key)."""

    is_configured: bool
    resource_id: str
    source_name: str
    attribution_url: str


class AgmarknetSyncRequest(BaseModel):
    """Optional server-side filters when pulling daily mandi prices from data.gov.in."""

    state: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    commodity: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=100, ge=1, le=500)

    @field_validator("state", "district", "commodity")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AgmarknetSyncResponse(BaseModel):
    """Structured audit summary of a live Agmarknet mandi price sync."""

    source_id: UUID
    source_name: str
    fetched_records: int
    matched_records: int
    inserted_observations: int
    skipped_duplicates: int
    skipped_invalid: int
    unmatched_commodities: list[str]
    synced_at: datetime
