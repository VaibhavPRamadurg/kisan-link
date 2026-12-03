"""API routes for clearly labelled Simulated Payments (no real funds moved)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.payments.schemas import (
    SimulatedPaymentConfirmRequest,
    SimulatedPaymentReceiptResponse,
)
from app.domains.payments.service import (
    confirm_simulated_payment,
    get_simulated_payment_receipt,
)

router = APIRouter(prefix="/payments/simulated", tags=["payments"])


@router.post(
    "/{intent_id}/confirm",
    response_model=SimulatedPaymentReceiptResponse,
    summary="Confirm or fail a simulated payment intent (NO REAL FUNDS MOVED)",
    description=(
        "Explicitly simulates payment success or failure for a consumer order. "
        "Never accepts card, UPI, or bank credentials (`extra='forbid'`)."
    ),
)
def confirm_simulated_payment_route(
    intent_id: UUID,
    payload: SimulatedPaymentConfirmRequest,
    actor: Annotated[User, Depends(require_roles(UserRole.CONSUMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> SimulatedPaymentReceiptResponse:
    return confirm_simulated_payment(db, actor=actor, intent_id=intent_id, payload=payload)


@router.get(
    "/{intent_id}/receipt",
    response_model=SimulatedPaymentReceiptResponse,
    summary="Get simulated payment receipt & attempt log (owner or admin only)",
)
def get_simulated_payment_receipt_route(
    intent_id: UUID,
    actor: Annotated[User, Depends(require_roles(UserRole.CONSUMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> SimulatedPaymentReceiptResponse:
    return get_simulated_payment_receipt(db, actor=actor, intent_id=intent_id)
