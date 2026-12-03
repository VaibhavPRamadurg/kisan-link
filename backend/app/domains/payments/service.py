"""Service layer for clearly labelled Simulated Payment confirmation & receipts."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.domains.auth.models import User, UserRole
from app.domains.orders.models import Order, OrderLine, OrderStatus
from app.domains.orders.state_machine import validate_order_transition
from app.domains.payments.models import (
    SimulatedPaymentAttempt,
    SimulatedPaymentIntent,
    SimulatedPaymentStatus,
)
from app.domains.payments.schemas import (
    SimulatedPaymentAttemptResponse,
    SimulatedPaymentConfirmRequest,
    SimulatedPaymentReceiptResponse,
)
from app.domains.payments.state_machine import validate_simulated_payment_transition
from app.domains.products.models import ListingInventory


def _get_authorized_intent(
    db: Session,
    *,
    actor: User,
    intent_id: UUID,
) -> tuple[SimulatedPaymentIntent, Order]:
    intent = db.get(SimulatedPaymentIntent, intent_id)
    if intent is None:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Simulated payment intent not found.",
        )
    if actor.role != UserRole.ADMIN.value and intent.consumer_id != actor.id:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Simulated payment intent not found.",
        )
    order = db.get(Order, intent.order_id)
    if order is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Associated order not found.")
    return intent, order


def _serialize_receipt(
    db: Session,
    intent: SimulatedPaymentIntent,
    order: Order,
) -> SimulatedPaymentReceiptResponse:
    attempts = list(
        db.scalars(
            select(SimulatedPaymentAttempt)
            .where(SimulatedPaymentAttempt.intent_id == intent.id)
            .order_by(SimulatedPaymentAttempt.created_at.asc(), SimulatedPaymentAttempt.id.asc())
        ).all()
    )
    return SimulatedPaymentReceiptResponse(
        intent_id=intent.id,
        order_id=order.id,
        order_status=OrderStatus(order.status),
        status=SimulatedPaymentStatus(intent.status),
        is_simulated=intent.is_simulated,
        amount_minor=intent.amount_minor,
        currency=intent.currency,
        receipt_code=intent.receipt_code,
        disclaimer_text=intent.disclaimer_text,
        created_at=intent.created_at,
        updated_at=intent.updated_at,
        attempts=[
            SimulatedPaymentAttemptResponse(
                id=a.id,
                outcome=SimulatedPaymentStatus(a.outcome),
                is_simulated=a.is_simulated,
                failure_reason=a.failure_reason,
                created_at=a.created_at,
            )
            for a in attempts
        ],
    )


def confirm_simulated_payment(
    db: Session,
    *,
    actor: User,
    intent_id: UUID,
    payload: SimulatedPaymentConfirmRequest,
) -> SimulatedPaymentReceiptResponse:
    """Record a simulated payment attempt and atomically confirm order + deduct reserved stock."""
    intent, order = _get_authorized_intent(db, actor=actor, intent_id=intent_id)
    current_payment_status = SimulatedPaymentStatus(intent.status)
    target_payment_status = (
        SimulatedPaymentStatus.SIMULATED_SUCCEEDED
        if payload.outcome == "succeed"
        else SimulatedPaymentStatus.SIMULATED_FAILED
    )

    validate_simulated_payment_transition(current_payment_status, target_payment_status)

    if target_payment_status == SimulatedPaymentStatus.SIMULATED_SUCCEEDED:
        validate_order_transition(
            OrderStatus(order.status),
            OrderStatus.CONFIRMED,
            actor_role=UserRole(actor.role),
        )
        lines = list(
            db.scalars(
                select(OrderLine)
                .where(OrderLine.order_id == order.id)
                .order_by(OrderLine.listing_id.asc())
            ).all()
        )
        for line in lines:
            inventory = db.scalar(
                select(ListingInventory).where(ListingInventory.listing_id == line.listing_id)
            )
            if inventory is not None:
                inventory.reserved_quantity = max(
                    Decimal("0.000"),
                    inventory.reserved_quantity - line.quantity,
                )

        order.status = OrderStatus.CONFIRMED.value
        intent.receipt_code = f"SIM-RCPT-{intent.id.hex[:10].upper()}"

    intent.status = target_payment_status.value
    db.add(
        SimulatedPaymentAttempt(
            intent_id=intent.id,
            outcome=target_payment_status.value,
            is_simulated=True,
            failure_reason=payload.failure_reason if payload.outcome == "fail" else None,
            actor_id=actor.id,
        )
    )

    record_audit_event(
        db,
        actor_id=actor.id,
        action="simulated_payment.confirmed",
        target_type="simulated_payment_intent",
        target_id=intent.id,
        payload={
            "order_id": str(order.id),
            "outcome": target_payment_status.value,
            "is_simulated": True,
            "receipt_code": intent.receipt_code,
        },
    )
    db.commit()
    db.refresh(intent)
    db.refresh(order)
    return _serialize_receipt(db, intent, order)


def get_simulated_payment_receipt(
    db: Session,
    *,
    actor: User,
    intent_id: UUID,
) -> SimulatedPaymentReceiptResponse:
    """Return the simulated payment receipt and attempt log for owner or admin."""
    intent, order = _get_authorized_intent(db, actor=actor, intent_id=intent_id)
    return _serialize_receipt(db, intent, order)
