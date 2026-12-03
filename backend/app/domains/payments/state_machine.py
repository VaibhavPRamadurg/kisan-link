"""Explicit simulated payment state machine (reconciliation-safe)."""

from app.core.errors import AppError
from app.domains.payments.models import SimulatedPaymentStatus

ALLOWED_SIMULATED_PAYMENT_TRANSITIONS: dict[
    SimulatedPaymentStatus, frozenset[SimulatedPaymentStatus]
] = {
    SimulatedPaymentStatus.SIMULATED_PENDING: frozenset(
        {
            SimulatedPaymentStatus.SIMULATED_SUCCEEDED,
            SimulatedPaymentStatus.SIMULATED_FAILED,
            SimulatedPaymentStatus.SIMULATED_CANCELLED,
        }
    ),
    SimulatedPaymentStatus.SIMULATED_FAILED: frozenset(
        {
            SimulatedPaymentStatus.SIMULATED_SUCCEEDED,
            SimulatedPaymentStatus.SIMULATED_FAILED,
            SimulatedPaymentStatus.SIMULATED_CANCELLED,
        }
    ),
    SimulatedPaymentStatus.SIMULATED_SUCCEEDED: frozenset(
        {SimulatedPaymentStatus.SIMULATED_REFUNDED}
    ),
    SimulatedPaymentStatus.SIMULATED_CANCELLED: frozenset(),
    SimulatedPaymentStatus.SIMULATED_REFUNDED: frozenset(),
}


def validate_simulated_payment_transition(
    current: SimulatedPaymentStatus,
    target: SimulatedPaymentStatus,
) -> None:
    """Enforce reconciliation-safe simulated payment transitions."""
    if target not in ALLOWED_SIMULATED_PAYMENT_TRANSITIONS[current]:
        raise AppError(
            status_code=409,
            code="INVALID_TRANSITION",
            message=(
                f"Cannot transition simulated payment from '{current.value}' to '{target.value}'."
            ),
        )
