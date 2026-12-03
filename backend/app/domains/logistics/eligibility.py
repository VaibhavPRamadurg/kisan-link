"""Transparent, rule-based shared-delivery feasibility engine.

No opaque optimization claims are made. Every eligibility decision checks 6 explicit
rules and returns plain-language reasons whenever an order cannot join a batch:
1. Order state (`confirmed`, `preparing`, or `ready_for_pickup_or_delivery` only).
2. Service area match (active area, matching state + district + optional postal prefix).
3. Delivery time-window overlap (when the order specifies a requested window).
4. Capacity bounds (weight in kg and max order count).
5. Handling compatibility (`chilled` requires `chilled` batch; `fragile` requires `fragile`
   batch; `ambient` fits `ambient` or `fragile`, while `chilled` batches stay cold-chain only).
6. Batch status (`planned` or `assigned`) and active assignment lock (cannot double-assign).
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.domains.logistics.models import (
    DeliveryAssignmentStatus,
    DeliveryBatchStatus,
    HandlingRequirement,
)
from app.domains.orders.models import OrderStatus

ELIGIBLE_ORDER_STATUSES: frozenset[OrderStatus] = frozenset(
    {
        OrderStatus.CONFIRMED,
        OrderStatus.PREPARING,
        OrderStatus.READY_FOR_PICKUP_OR_DELIVERY,
    }
)

ASSIGNABLE_BATCH_STATUSES: frozenset[DeliveryBatchStatus] = frozenset(
    {
        DeliveryBatchStatus.PLANNED,
        DeliveryBatchStatus.ASSIGNED,
    }
)

LOCKING_ASSIGNMENT_STATUSES: frozenset[DeliveryAssignmentStatus] = frozenset(
    {
        DeliveryAssignmentStatus.ASSIGNED,
        DeliveryAssignmentStatus.DISPATCHED,
        DeliveryAssignmentStatus.DELIVERED,
    }
)


@dataclass(frozen=True)
class EligibilityDecision:
    """Explicit feasibility outcome with human-readable reasons."""

    is_eligible: bool
    reasons: list[str]


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _is_handling_compatible(
    order_handling: HandlingRequirement,
    batch_handling: HandlingRequirement,
) -> bool:
    if order_handling == HandlingRequirement.CHILLED:
        return batch_handling == HandlingRequirement.CHILLED
    if order_handling == HandlingRequirement.FRAGILE:
        return batch_handling == HandlingRequirement.FRAGILE
    # Ambient produce fits ambient or fragile batches; chilled batches stay cold-chain dedicated.
    return batch_handling in (HandlingRequirement.AMBIENT, HandlingRequirement.FRAGILE)


def evaluate_shared_delivery_eligibility(
    *,
    order_status: OrderStatus,
    delivery_address_snapshot: dict[str, Any],
    estimated_weight_kg: Decimal,
    order_handling: HandlingRequirement,
    requested_window_start_at: datetime | None,
    requested_window_end_at: datetime | None,
    existing_assignment_status: DeliveryAssignmentStatus | None,
    existing_batch_id: UUID | None,
    target_batch_id: UUID,
    batch_status: DeliveryBatchStatus,
    batch_window_start_at: datetime,
    batch_window_end_at: datetime,
    batch_max_weight_kg: Decimal,
    batch_reserved_weight_kg: Decimal,
    batch_max_orders: int,
    batch_assigned_orders_count: int,
    batch_handling: HandlingRequirement,
    service_area_active: bool,
    service_area_district: str,
    service_area_state: str,
    service_area_postal_prefixes: list[str],
) -> EligibilityDecision:
    """Evaluate all 6 shared-delivery feasibility rules deterministically."""
    reasons: list[str] = []

    # Rule 1: Order state
    if order_status not in ELIGIBLE_ORDER_STATUSES:
        reasons.append(
            f"Order status '{order_status.value}' is not eligible for shared delivery "
            "(must be confirmed, preparing, or ready_for_pickup_or_delivery)."
        )

    # Rule 2: Service area match
    if not service_area_active:
        reasons.append("Target batch service area is inactive.")
    else:
        order_state = str(delivery_address_snapshot.get("state", "")).strip().lower()
        order_district = str(delivery_address_snapshot.get("district", "")).strip().lower()
        order_postal = str(delivery_address_snapshot.get("postal_code", "")).strip()
        if (
            order_state != service_area_state.strip().lower()
            or order_district != service_area_district.strip().lower()
        ):
            reasons.append(
                f"Delivery address ({delivery_address_snapshot.get('district', 'unknown')}, "
                f"{delivery_address_snapshot.get('state', 'unknown')}) is outside service area "
                f"({service_area_district}, {service_area_state})."
            )
        elif service_area_postal_prefixes and not any(
            order_postal.startswith(prefix.strip())
            for prefix in service_area_postal_prefixes
            if prefix.strip()
        ):
            reasons.append(
                f"Delivery postal code '{order_postal}' does not match allowed postal prefixes "
                f"for this service area."
            )

    # Rule 3: Time window overlap
    b_start = _ensure_utc(batch_window_start_at)
    b_end = _ensure_utc(batch_window_end_at)
    if requested_window_start_at is not None and requested_window_end_at is not None:
        r_start = _ensure_utc(requested_window_start_at)
        r_end = _ensure_utc(requested_window_end_at)
        if not (r_start < b_end and b_start < r_end):
            reasons.append("Requested delivery window does not overlap with the batch window.")

    # Rule 4: Capacity bounds (weight & order count)
    if estimated_weight_kg <= Decimal("0"):
        reasons.append("Order estimated weight must be strictly positive.")
    elif batch_reserved_weight_kg + estimated_weight_kg > batch_max_weight_kg:
        remaining = max(Decimal("0.000"), batch_max_weight_kg - batch_reserved_weight_kg)
        reasons.append(
            f"Order weight ({estimated_weight_kg} kg) exceeds remaining batch weight capacity "
            f"({remaining} kg remaining of {batch_max_weight_kg} kg)."
        )

    if batch_assigned_orders_count + 1 > batch_max_orders:
        reasons.append(f"Batch has reached its maximum order capacity ({batch_max_orders} orders).")

    # Rule 5: Handling compatibility
    if not _is_handling_compatible(order_handling, batch_handling):
        reasons.append(
            f"Handling requirement '{order_handling.value}' is incompatible with batch handling "
            f"mode '{batch_handling.value}'."
        )

    # Rule 6: Batch status & active assignment lock
    if batch_status not in ASSIGNABLE_BATCH_STATUSES:
        reasons.append(
            f"Batch status '{batch_status.value}' cannot accept new assignments "
            "(must be planned or assigned)."
        )

    if existing_assignment_status in LOCKING_ASSIGNMENT_STATUSES and existing_batch_id is not None:
        if existing_batch_id == target_batch_id:
            reasons.append("Order is already assigned to this delivery batch.")
        else:
            reasons.append(
                "Order already has an active assignment to another batch; unassign it first."
            )

    return EligibilityDecision(is_eligible=len(reasons) == 0, reasons=reasons)
