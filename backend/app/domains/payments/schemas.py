"""Pydantic schemas for Simulated Payments (strictly rejects payment instrument fields)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domains.orders.models import OrderStatus
from app.domains.payments.models import SimulatedPaymentStatus


class SimulatedPaymentConfirmRequest(BaseModel):
    """Strict simulated confirmation payload.

    `extra="forbid"` guarantees that any attempt to pass card numbers, CVV, UPI IDs,
    or bank details is rejected at the API boundary (`422`).
    """

    model_config = ConfigDict(extra="forbid")

    outcome: Literal["succeed", "fail"]
    failure_reason: str | None = Field(default=None, max_length=240)


class SimulatedPaymentAttemptResponse(BaseModel):
    id: UUID
    outcome: SimulatedPaymentStatus
    is_simulated: bool
    failure_reason: str | None
    created_at: datetime


class SimulatedPaymentReceiptResponse(BaseModel):
    intent_id: UUID
    order_id: UUID
    order_status: OrderStatus
    status: SimulatedPaymentStatus
    is_simulated: bool
    amount_minor: int
    currency: str
    receipt_code: str | None
    disclaimer_text: str
    created_at: datetime
    updated_at: datetime
    attempts: list[SimulatedPaymentAttemptResponse]
