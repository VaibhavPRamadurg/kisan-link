"""Pydantic schemas for Cart, Checkout, and Order lifecycle endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.domains.orders.models import OrderStatus
from app.domains.payments.models import SimulatedPaymentStatus
from app.domains.products.models import ProduceUnit


class CartItemUpsertRequest(BaseModel):
    listing_id: UUID
    quantity: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=3)


class CartItemQuantityUpdateRequest(BaseModel):
    quantity: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=3)


class CartItemResponse(BaseModel):
    listing_id: UUID
    title: str
    product_name: str
    unit: ProduceUnit
    unit_price_minor: int
    currency: str
    quantity: Decimal
    line_total_minor: int
    available_quantity: Decimal
    is_eligible: bool
    location_label: str


class CartResponse(BaseModel):
    items: list[CartItemResponse]
    subtotal_minor: int
    currency: str


class CheckoutRequest(BaseModel):
    address_id: UUID
    idempotency_key: str = Field(min_length=4, max_length=120)

    @field_validator("idempotency_key")
    @classmethod
    def strip_key(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 4:
            raise ValueError("idempotency_key must be at least 4 non-whitespace characters.")
        return cleaned


class OrderLineResponse(BaseModel):
    id: UUID
    listing_id: UUID
    farmer_id: UUID
    product_id: UUID
    listing_title_snapshot: str
    product_name_snapshot: str
    unit_snapshot: ProduceUnit
    unit_price_minor_snapshot: int
    quantity: Decimal
    line_total_minor: int
    currency: str


class SimulatedPaymentSummary(BaseModel):
    intent_id: UUID
    status: SimulatedPaymentStatus
    is_simulated: bool
    amount_minor: int
    currency: str
    receipt_code: str | None
    disclaimer_text: str


class OrderResponse(BaseModel):
    id: UUID
    consumer_id: UUID
    idempotency_key: str
    status: OrderStatus
    currency: str
    subtotal_minor: int
    total_minor: int
    delivery_address_snapshot: dict[str, Any]
    cancellation_reason: str | None
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    lines: list[OrderLineResponse]
    simulated_payment: SimulatedPaymentSummary | None


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    next_cursor: str | None


class OrderTransitionRequest(BaseModel):
    target_status: OrderStatus


class OrderCancelRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Cancellation reason must be at least 3 characters.")
        return cleaned
