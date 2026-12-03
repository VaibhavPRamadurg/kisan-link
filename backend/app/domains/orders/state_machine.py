"""Explicit order state machine and exact Decimal money rounding helpers."""

from decimal import ROUND_HALF_UP, Decimal

from app.core.errors import AppError
from app.domains.auth.models import UserRole
from app.domains.orders.models import OrderStatus

ALLOWED_ORDER_TRANSITIONS: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.PENDING_SIMULATED_PAYMENT: frozenset(
        {OrderStatus.CONFIRMED, OrderStatus.CANCELLED}
    ),
    OrderStatus.CONFIRMED: frozenset({OrderStatus.PREPARING, OrderStatus.CANCELLED}),
    OrderStatus.PREPARING: frozenset(
        {OrderStatus.READY_FOR_PICKUP_OR_DELIVERY, OrderStatus.CANCELLED}
    ),
    OrderStatus.READY_FOR_PICKUP_OR_DELIVERY: frozenset(
        {OrderStatus.COMPLETED, OrderStatus.CANCELLED}
    ),
    OrderStatus.COMPLETED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
}

CONSUMER_CANCELLABLE_STATUSES: frozenset[OrderStatus] = frozenset(
    {OrderStatus.PENDING_SIMULATED_PAYMENT, OrderStatus.CONFIRMED}
)

FARMER_FULFILLMENT_TARGETS: frozenset[OrderStatus] = frozenset(
    {
        OrderStatus.PREPARING,
        OrderStatus.READY_FOR_PICKUP_OR_DELIVERY,
        OrderStatus.COMPLETED,
    }
)


def compute_line_total_minor(unit_price_minor: int, quantity: Decimal) -> int:
    """Compute strictly positive integer minor units using exact Decimal ROUND_HALF_UP."""
    if unit_price_minor <= 0:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Unit price must be strictly positive.",
        )
    if quantity <= Decimal("0"):
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Order quantity must be strictly positive.",
        )
    raw = (Decimal(unit_price_minor) * quantity).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    total = int(raw)
    if total <= 0:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Computed line total rounds below 1 minor unit.",
        )
    return total


def validate_order_transition(
    current: OrderStatus,
    target: OrderStatus,
    *,
    actor_role: UserRole,
) -> None:
    """Validate an order state transition against both graph edges and role rules."""
    if target not in ALLOWED_ORDER_TRANSITIONS[current]:
        raise AppError(
            status_code=409,
            code="INVALID_TRANSITION",
            message=f"Cannot transition order from '{current.value}' to '{target.value}'.",
        )

    if target == OrderStatus.CONFIRMED:
        # Orders are confirmed only through simulated payment confirmation.
        if actor_role not in (UserRole.CONSUMER, UserRole.ADMIN):
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message="Only the ordering consumer or an admin can confirm simulated payment.",
            )
        return

    if target in FARMER_FULFILLMENT_TARGETS:
        if actor_role not in (UserRole.FARMER, UserRole.ADMIN):
            raise AppError(
                status_code=403,
                code="FORBIDDEN",
                message="Only the fulfilling farmer or an admin can advance fulfillment status.",
            )
        return

    if target == OrderStatus.CANCELLED:
        if actor_role == UserRole.ADMIN:
            return
        if actor_role == UserRole.CONSUMER and current in CONSUMER_CANCELLABLE_STATUSES:
            return
        raise AppError(
            status_code=403,
            code="FORBIDDEN",
            message=(
                f"Role '{actor_role.value}' cannot cancel an order in status '{current.value}'."
            ),
        )
