"""Explicit state-machine validators for delivery batches and order assignments."""

from app.core.errors import AppError
from app.domains.logistics.models import DeliveryAssignmentStatus, DeliveryBatchStatus

ALLOWED_BATCH_TRANSITIONS: dict[DeliveryBatchStatus, frozenset[DeliveryBatchStatus]] = {
    DeliveryBatchStatus.PLANNED: frozenset(
        {
            DeliveryBatchStatus.ASSIGNED,
            DeliveryBatchStatus.DISPATCHED,
            DeliveryBatchStatus.CANCELLED,
        }
    ),
    DeliveryBatchStatus.ASSIGNED: frozenset(
        {
            DeliveryBatchStatus.PLANNED,
            DeliveryBatchStatus.DISPATCHED,
            DeliveryBatchStatus.CANCELLED,
        }
    ),
    DeliveryBatchStatus.DISPATCHED: frozenset(
        {
            DeliveryBatchStatus.COMPLETED,
            DeliveryBatchStatus.CANCELLED,
        }
    ),
    DeliveryBatchStatus.COMPLETED: frozenset(),
    DeliveryBatchStatus.CANCELLED: frozenset(),
}

ALLOWED_ASSIGNMENT_TRANSITIONS: dict[
    DeliveryAssignmentStatus, frozenset[DeliveryAssignmentStatus]
] = {
    DeliveryAssignmentStatus.REQUESTED: frozenset(
        {
            DeliveryAssignmentStatus.ELIGIBLE,
            DeliveryAssignmentStatus.ASSIGNED,
            DeliveryAssignmentStatus.UNAVAILABLE,
            DeliveryAssignmentStatus.CANCELLED,
        }
    ),
    DeliveryAssignmentStatus.ELIGIBLE: frozenset(
        {
            DeliveryAssignmentStatus.ASSIGNED,
            DeliveryAssignmentStatus.UNAVAILABLE,
            DeliveryAssignmentStatus.CANCELLED,
        }
    ),
    DeliveryAssignmentStatus.ASSIGNED: frozenset(
        {
            DeliveryAssignmentStatus.DISPATCHED,
            DeliveryAssignmentStatus.REQUESTED,
            DeliveryAssignmentStatus.CANCELLED,
        }
    ),
    DeliveryAssignmentStatus.DISPATCHED: frozenset(
        {
            DeliveryAssignmentStatus.DELIVERED,
            DeliveryAssignmentStatus.FAILED,
            DeliveryAssignmentStatus.CANCELLED,
        }
    ),
    DeliveryAssignmentStatus.FAILED: frozenset(
        {
            DeliveryAssignmentStatus.REQUESTED,
            DeliveryAssignmentStatus.CANCELLED,
        }
    ),
    DeliveryAssignmentStatus.UNAVAILABLE: frozenset(
        {
            DeliveryAssignmentStatus.REQUESTED,
            DeliveryAssignmentStatus.ASSIGNED,
            DeliveryAssignmentStatus.CANCELLED,
        }
    ),
    DeliveryAssignmentStatus.DELIVERED: frozenset(),
    DeliveryAssignmentStatus.CANCELLED: frozenset(),
}


def validate_batch_transition(
    current: DeliveryBatchStatus,
    target: DeliveryBatchStatus,
) -> None:
    if target not in ALLOWED_BATCH_TRANSITIONS[current]:
        raise AppError(
            status_code=409,
            code="INVALID_TRANSITION",
            message=(
                f"Cannot transition delivery batch from '{current.value}' to '{target.value}'."
            ),
        )


def validate_assignment_transition(
    current: DeliveryAssignmentStatus,
    target: DeliveryAssignmentStatus,
) -> None:
    if target not in ALLOWED_ASSIGNMENT_TRANSITIONS[current]:
        raise AppError(
            status_code=409,
            code="INVALID_TRANSITION",
            message=(
                f"Cannot transition delivery assignment from '{current.value}' to '{target.value}'."
            ),
        )
