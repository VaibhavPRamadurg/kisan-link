"""Pydantic request and response schemas for Logistics & Shared-Delivery APIs."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domains.logistics.models import (
    DeliveryAssignmentStatus,
    DeliveryBatchStatus,
    HandlingRequirement,
)


class ServiceAreaCreateRequest(BaseModel):
    slug: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9][a-z0-9-]{1,78}[a-z0-9]$",
    )
    name: str = Field(min_length=2, max_length=160)
    district: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    postal_prefixes: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("name", "district", "state")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("postal_prefixes")
    @classmethod
    def clean_prefixes(cls, values: list[str]) -> list[str]:
        return [v.strip() for v in values if v.strip()]


class ServiceAreaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    district: str
    state: str
    postal_prefixes: list[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ServiceAreaListResponse(BaseModel):
    items: list[ServiceAreaResponse]


class DeliveryBatchCreateRequest(BaseModel):
    service_area_id: UUID
    batch_code: str = Field(min_length=3, max_length=64)
    route_label: str = Field(min_length=2, max_length=160)
    window_start_at: datetime
    window_end_at: datetime
    max_weight_kg: Decimal = Field(gt=Decimal("0"), max_digits=10, decimal_places=3)
    max_orders: int = Field(gt=0, le=500)
    handling_mode: HandlingRequirement = HandlingRequirement.AMBIENT

    @field_validator("batch_code", "route_label")
    @classmethod
    def strip_strings(cls, value: str) -> str:
        return value.strip()

    @field_validator("window_start_at", "window_end_at")
    @classmethod
    def normalize_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_window(self) -> "DeliveryBatchCreateRequest":
        if self.window_end_at <= self.window_start_at:
            raise ValueError("window_end_at must be strictly after window_start_at.")
        return self


class DeliveryAssignmentSummary(BaseModel):
    id: UUID
    order_id: UUID
    batch_id: UUID | None
    status: DeliveryAssignmentStatus
    estimated_weight_kg: Decimal
    handling_requirement: HandlingRequirement
    requested_window_start_at: datetime | None
    requested_window_end_at: datetime | None
    eligibility_reasons: list[str]
    status_notes: str | None
    created_at: datetime
    updated_at: datetime


class DeliveryBatchResponse(BaseModel):
    id: UUID
    service_area_id: UUID
    service_area_name: str
    service_area_district: str
    service_area_state: str
    batch_code: str
    route_label: str
    window_start_at: datetime
    window_end_at: datetime
    max_weight_kg: Decimal
    reserved_weight_kg: Decimal
    max_orders: int
    assigned_orders_count: int
    handling_mode: HandlingRequirement
    status: DeliveryBatchStatus
    assignments: list[DeliveryAssignmentSummary]
    created_at: datetime
    updated_at: datetime


class DeliveryBatchListResponse(BaseModel):
    items: list[DeliveryBatchResponse]


class BatchOrderCheckRequest(BaseModel):
    order_id: UUID
    estimated_weight_kg: Decimal = Field(gt=Decimal("0"), max_digits=10, decimal_places=3)
    handling_requirement: HandlingRequirement = HandlingRequirement.AMBIENT
    requested_window_start_at: datetime | None = None
    requested_window_end_at: datetime | None = None
    status_notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_requested_window(self) -> "BatchOrderCheckRequest":
        start = self.requested_window_start_at
        end = self.requested_window_end_at
        if (start is None) != (end is None):
            raise ValueError(
                "Provide both requested_window_start_at and requested_window_end_at, or neither."
            )
        if start is not None and end is not None:
            s_utc = start.replace(tzinfo=UTC) if start.tzinfo is None else start.astimezone(UTC)
            e_utc = end.replace(tzinfo=UTC) if end.tzinfo is None else end.astimezone(UTC)
            if e_utc <= s_utc:
                raise ValueError(
                    "requested_window_end_at must be strictly after requested_window_start_at."
                )
            self.requested_window_start_at = s_utc
            self.requested_window_end_at = e_utc
        return self


class EligibilityCheckResponse(BaseModel):
    order_id: UUID
    batch_id: UUID
    is_eligible: bool
    reasons: list[str]


class BatchStatusUpdateRequest(BaseModel):
    target_status: DeliveryBatchStatus
    reason: str | None = Field(default=None, max_length=500)


class AssignmentUnassignRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Unassign reason must be at least 3 characters.")
        return cleaned


class OrderDeliveryStatusResponse(BaseModel):
    order_id: UUID
    status: DeliveryAssignmentStatus
    status_summary: str
    assignment_id: UUID | None
    batch_id: UUID | None
    batch_code: str | None
    route_label: str | None
    window_start_at: datetime | None
    window_end_at: datetime | None
    handling_requirement: HandlingRequirement | None
    estimated_weight_kg: Decimal | None
    eligibility_reasons: list[str]
    status_notes: str | None
    updated_at: datetime | None


class BatchMapStop(BaseModel):
    """Single pickup or dropoff stop plotted on the admin shared-delivery dispatch map."""

    stop_type: Literal["pickup", "dropoff"]
    stop_id: UUID
    label: str
    area_summary: str
    latitude: float | None
    longitude: float | None
    has_coordinates: bool
    related_order_ids: list[UUID]
    estimated_weight_kg: Decimal | None = None


class BatchDispatchMapResponse(BaseModel):
    """Admin-only dispatch map payload with stored pickup/dropoff coordinates (never live GPS)."""

    batch_id: UUID
    batch_code: str
    route_label: str
    service_area_name: str
    service_area_district: str
    service_area_state: str
    status: DeliveryBatchStatus
    pickup_stops: list[BatchMapStop]
    dropoff_stops: list[BatchMapStop]
    mapped_stops_count: int
    unmapped_stops_count: int
    is_live_tracking: bool = False
    coordinate_source_note: str
