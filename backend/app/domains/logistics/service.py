"""Service layer for Service Areas, Shared-Delivery Batches, Assignments, and Tracking."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.domains.auth.models import User, UserRole
from app.domains.logistics.eligibility import evaluate_shared_delivery_eligibility
from app.domains.logistics.models import (
    DeliveryAssignment,
    DeliveryAssignmentStatus,
    DeliveryBatch,
    DeliveryBatchStatus,
    HandlingRequirement,
    ServiceArea,
)
from app.domains.logistics.schemas import (
    BatchDispatchMapResponse,
    BatchMapStop,
    BatchOrderCheckRequest,
    DeliveryAssignmentSummary,
    DeliveryBatchCreateRequest,
    DeliveryBatchResponse,
    EligibilityCheckResponse,
    OrderDeliveryStatusResponse,
    ServiceAreaCreateRequest,
)
from app.domains.logistics.state_machine import (
    validate_assignment_transition,
    validate_batch_transition,
)
from app.domains.orders.models import Order, OrderLine, OrderStatus
from app.domains.users.models import Address, Profile


def create_service_area(
    db: Session,
    *,
    actor: User,
    payload: ServiceAreaCreateRequest,
) -> ServiceArea:
    existing = db.scalar(select(ServiceArea).where(ServiceArea.slug == payload.slug))
    if existing is not None:
        raise AppError(
            status_code=409,
            code="CONFLICT",
            message=f"Service area with slug '{payload.slug}' already exists.",
        )

    area = ServiceArea(
        slug=payload.slug,
        name=payload.name,
        district=payload.district,
        state=payload.state,
        postal_prefixes=payload.postal_prefixes,
        is_active=True,
    )
    db.add(area)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        action="logistics.service_area.created",
        target_type="service_area",
        target_id=area.id,
        payload={
            "slug": area.slug,
            "district": area.district,
            "state": area.state,
            "postal_prefixes": area.postal_prefixes,
        },
    )
    db.commit()
    db.refresh(area)
    return area


def list_service_areas(db: Session, *, active_only: bool = False) -> list[ServiceArea]:
    stmt = select(ServiceArea).order_by(ServiceArea.state.asc(), ServiceArea.name.asc())
    if active_only:
        stmt = stmt.where(ServiceArea.is_active.is_(True))
    return list(db.scalars(stmt).all())


def _serialize_assignment(assignment: DeliveryAssignment) -> DeliveryAssignmentSummary:
    return DeliveryAssignmentSummary(
        id=assignment.id,
        order_id=assignment.order_id,
        batch_id=assignment.batch_id,
        status=DeliveryAssignmentStatus(assignment.status),
        estimated_weight_kg=assignment.estimated_weight_kg,
        handling_requirement=HandlingRequirement(assignment.handling_requirement),
        requested_window_start_at=assignment.requested_window_start_at,
        requested_window_end_at=assignment.requested_window_end_at,
        eligibility_reasons=list(assignment.eligibility_reasons),
        status_notes=assignment.status_notes,
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


def _serialize_batch(
    db: Session,
    batch: DeliveryBatch,
    area: ServiceArea,
) -> DeliveryBatchResponse:
    assignments = list(
        db.scalars(
            select(DeliveryAssignment)
            .where(DeliveryAssignment.batch_id == batch.id)
            .order_by(DeliveryAssignment.created_at.asc())
        ).all()
    )
    return DeliveryBatchResponse(
        id=batch.id,
        service_area_id=batch.service_area_id,
        service_area_name=area.name,
        service_area_district=area.district,
        service_area_state=area.state,
        batch_code=batch.batch_code,
        route_label=batch.route_label,
        window_start_at=batch.window_start_at,
        window_end_at=batch.window_end_at,
        max_weight_kg=batch.max_weight_kg,
        reserved_weight_kg=batch.reserved_weight_kg,
        max_orders=batch.max_orders,
        assigned_orders_count=batch.assigned_orders_count,
        handling_mode=HandlingRequirement(batch.handling_mode),
        status=DeliveryBatchStatus(batch.status),
        assignments=[_serialize_assignment(a) for a in assignments],
        created_at=batch.created_at,
        updated_at=batch.updated_at,
    )


def create_delivery_batch(
    db: Session,
    *,
    actor: User,
    payload: DeliveryBatchCreateRequest,
) -> DeliveryBatchResponse:
    area = db.get(ServiceArea, payload.service_area_id)
    if area is None or not area.is_active:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Active service area not found.",
        )

    dup = db.scalar(select(DeliveryBatch).where(DeliveryBatch.batch_code == payload.batch_code))
    if dup is not None:
        raise AppError(
            status_code=409,
            code="CONFLICT",
            message=f"Delivery batch code '{payload.batch_code}' already exists.",
        )

    batch = DeliveryBatch(
        service_area_id=area.id,
        batch_code=payload.batch_code,
        route_label=payload.route_label,
        window_start_at=payload.window_start_at,
        window_end_at=payload.window_end_at,
        max_weight_kg=payload.max_weight_kg,
        reserved_weight_kg=Decimal("0.000"),
        max_orders=payload.max_orders,
        assigned_orders_count=0,
        handling_mode=payload.handling_mode.value,
        status=DeliveryBatchStatus.PLANNED.value,
        created_by_user_id=actor.id,
    )
    db.add(batch)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        action="logistics.batch.created",
        target_type="delivery_batch",
        target_id=batch.id,
        payload={
            "batch_code": batch.batch_code,
            "service_area_id": str(area.id),
            "max_weight_kg": str(batch.max_weight_kg),
            "max_orders": batch.max_orders,
            "handling_mode": batch.handling_mode,
        },
    )
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, area)


def list_delivery_batches(
    db: Session,
    *,
    status_filter: DeliveryBatchStatus | None = None,
) -> list[DeliveryBatchResponse]:
    stmt = (
        select(DeliveryBatch, ServiceArea)
        .join(ServiceArea, DeliveryBatch.service_area_id == ServiceArea.id)
        .order_by(DeliveryBatch.window_start_at.desc(), DeliveryBatch.id.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(DeliveryBatch.status == status_filter.value)
    rows = list(db.execute(stmt).all())
    return [_serialize_batch(db, batch, area) for batch, area in rows]


def _load_batch_and_order_for_check(
    db: Session,
    *,
    batch_id: UUID,
    order_id: UUID,
    for_update: bool = False,
) -> tuple[DeliveryBatch, ServiceArea, Order, DeliveryAssignment | None]:
    is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"
    batch_stmt = select(DeliveryBatch).where(DeliveryBatch.id == batch_id)
    if for_update and is_postgres:
        batch_stmt = batch_stmt.with_for_update()
    batch = db.scalar(batch_stmt)
    if batch is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Delivery batch not found.")

    area = db.get(ServiceArea, batch.service_area_id)
    if area is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Service area not found.")

    order = db.get(Order, order_id)
    if order is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")

    existing = db.scalar(select(DeliveryAssignment).where(DeliveryAssignment.order_id == order.id))
    return batch, area, order, existing


def check_order_batch_eligibility(
    db: Session,
    *,
    batch_id: UUID,
    payload: BatchOrderCheckRequest,
) -> EligibilityCheckResponse:
    """Dry-run the 6 transparent feasibility rules without mutating state."""
    batch, area, order, existing = _load_batch_and_order_for_check(
        db,
        batch_id=batch_id,
        order_id=payload.order_id,
        for_update=False,
    )
    decision = evaluate_shared_delivery_eligibility(
        order_status=OrderStatus(order.status),
        delivery_address_snapshot=dict(order.delivery_address_snapshot),
        estimated_weight_kg=payload.estimated_weight_kg,
        order_handling=payload.handling_requirement,
        requested_window_start_at=payload.requested_window_start_at,
        requested_window_end_at=payload.requested_window_end_at,
        existing_assignment_status=(
            DeliveryAssignmentStatus(existing.status) if existing is not None else None
        ),
        existing_batch_id=existing.batch_id if existing is not None else None,
        target_batch_id=batch.id,
        batch_status=DeliveryBatchStatus(batch.status),
        batch_window_start_at=batch.window_start_at,
        batch_window_end_at=batch.window_end_at,
        batch_max_weight_kg=batch.max_weight_kg,
        batch_reserved_weight_kg=batch.reserved_weight_kg,
        batch_max_orders=batch.max_orders,
        batch_assigned_orders_count=batch.assigned_orders_count,
        batch_handling=HandlingRequirement(batch.handling_mode),
        service_area_active=area.is_active,
        service_area_district=area.district,
        service_area_state=area.state,
        service_area_postal_prefixes=list(area.postal_prefixes),
    )
    return EligibilityCheckResponse(
        order_id=order.id,
        batch_id=batch.id,
        is_eligible=decision.is_eligible,
        reasons=decision.reasons,
    )


def assign_order_to_batch(
    db: Session,
    *,
    actor: User,
    batch_id: UUID,
    payload: BatchOrderCheckRequest,
) -> DeliveryBatchResponse:
    """Atomically verify all 6 feasibility rules, reserve batch capacity, and assign order."""
    batch, area, order, existing = _load_batch_and_order_for_check(
        db,
        batch_id=batch_id,
        order_id=payload.order_id,
        for_update=True,
    )
    decision = evaluate_shared_delivery_eligibility(
        order_status=OrderStatus(order.status),
        delivery_address_snapshot=dict(order.delivery_address_snapshot),
        estimated_weight_kg=payload.estimated_weight_kg,
        order_handling=payload.handling_requirement,
        requested_window_start_at=payload.requested_window_start_at,
        requested_window_end_at=payload.requested_window_end_at,
        existing_assignment_status=(
            DeliveryAssignmentStatus(existing.status) if existing is not None else None
        ),
        existing_batch_id=existing.batch_id if existing is not None else None,
        target_batch_id=batch.id,
        batch_status=DeliveryBatchStatus(batch.status),
        batch_window_start_at=batch.window_start_at,
        batch_window_end_at=batch.window_end_at,
        batch_max_weight_kg=batch.max_weight_kg,
        batch_reserved_weight_kg=batch.reserved_weight_kg,
        batch_max_orders=batch.max_orders,
        batch_assigned_orders_count=batch.assigned_orders_count,
        batch_handling=HandlingRequirement(batch.handling_mode),
        service_area_active=area.is_active,
        service_area_district=area.district,
        service_area_state=area.state,
        service_area_postal_prefixes=list(area.postal_prefixes),
    )
    if not decision.is_eligible:
        raise AppError(
            status_code=409,
            code="INELIGIBLE_FOR_SHARED_DELIVERY",
            message="; ".join(decision.reasons),
        )

    if existing is None:
        assignment = DeliveryAssignment(
            order_id=order.id,
            batch_id=batch.id,
            status=DeliveryAssignmentStatus.ASSIGNED.value,
            estimated_weight_kg=payload.estimated_weight_kg,
            handling_requirement=payload.handling_requirement.value,
            requested_window_start_at=payload.requested_window_start_at,
            requested_window_end_at=payload.requested_window_end_at,
            eligibility_reasons=[],
            assigned_by_user_id=actor.id,
            status_notes=payload.status_notes,
        )
        db.add(assignment)
        db.flush()
    else:
        validate_assignment_transition(
            DeliveryAssignmentStatus(existing.status),
            DeliveryAssignmentStatus.ASSIGNED,
        )
        existing.batch_id = batch.id
        existing.status = DeliveryAssignmentStatus.ASSIGNED.value
        existing.estimated_weight_kg = payload.estimated_weight_kg
        existing.handling_requirement = payload.handling_requirement.value
        existing.requested_window_start_at = payload.requested_window_start_at
        existing.requested_window_end_at = payload.requested_window_end_at
        existing.eligibility_reasons = []
        existing.assigned_by_user_id = actor.id
        existing.status_notes = payload.status_notes
        assignment = existing

    batch.reserved_weight_kg = batch.reserved_weight_kg + payload.estimated_weight_kg
    batch.assigned_orders_count = batch.assigned_orders_count + 1
    if batch.status == DeliveryBatchStatus.PLANNED.value:
        batch.status = DeliveryBatchStatus.ASSIGNED.value

    record_audit_event(
        db,
        actor_id=actor.id,
        action="logistics.assignment.assigned",
        target_type="delivery_assignment",
        target_id=assignment.id,
        payload={
            "order_id": str(order.id),
            "batch_id": str(batch.id),
            "batch_code": batch.batch_code,
            "estimated_weight_kg": str(payload.estimated_weight_kg),
            "handling_requirement": payload.handling_requirement.value,
        },
    )
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, area)


def unassign_order_from_batch(
    db: Session,
    *,
    actor: User,
    assignment_id: UUID,
    reason: str,
) -> DeliveryAssignmentSummary:
    """Release an assigned order back to `requested` and restore batch capacity (audited)."""
    assignment = db.get(DeliveryAssignment, assignment_id)
    if assignment is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Delivery assignment not found.")

    current = DeliveryAssignmentStatus(assignment.status)
    validate_assignment_transition(current, DeliveryAssignmentStatus.REQUESTED)

    old_batch_id = assignment.batch_id
    if old_batch_id is not None:
        batch = db.get(DeliveryBatch, old_batch_id)
        if batch is not None:
            batch.reserved_weight_kg = max(
                Decimal("0.000"),
                batch.reserved_weight_kg - assignment.estimated_weight_kg,
            )
            batch.assigned_orders_count = max(0, batch.assigned_orders_count - 1)
            if (
                batch.assigned_orders_count == 0
                and batch.status == DeliveryBatchStatus.ASSIGNED.value
            ):
                batch.status = DeliveryBatchStatus.PLANNED.value

    assignment.batch_id = None
    assignment.status = DeliveryAssignmentStatus.REQUESTED.value
    assignment.status_notes = reason

    record_audit_event(
        db,
        actor_id=actor.id,
        action="logistics.assignment.unassigned",
        target_type="delivery_assignment",
        target_id=assignment.id,
        payload={
            "order_id": str(assignment.order_id),
            "previous_batch_id": str(old_batch_id) if old_batch_id else None,
            "reason": reason,
        },
    )
    db.commit()
    db.refresh(assignment)
    return _serialize_assignment(assignment)


def update_batch_status(
    db: Session,
    *,
    actor: User,
    batch_id: UUID,
    target_status: DeliveryBatchStatus,
    reason: str | None = None,
) -> DeliveryBatchResponse:
    """Advance batch status and cascade status updates to its active assignments (audited)."""
    batch = db.get(DeliveryBatch, batch_id)
    if batch is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Delivery batch not found.")
    area = db.get(ServiceArea, batch.service_area_id)
    if area is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Service area not found.")

    current = DeliveryBatchStatus(batch.status)
    validate_batch_transition(current, target_status)

    assignments = list(
        db.scalars(select(DeliveryAssignment).where(DeliveryAssignment.batch_id == batch.id)).all()
    )

    if target_status == DeliveryBatchStatus.DISPATCHED:
        if not assignments:
            raise AppError(
                status_code=409,
                code="EMPTY_BATCH",
                message="Cannot dispatch a delivery batch with zero assigned orders.",
            )
        for item in assignments:
            if item.status == DeliveryAssignmentStatus.ASSIGNED.value:
                item.status = DeliveryAssignmentStatus.DISPATCHED.value
    elif target_status == DeliveryBatchStatus.COMPLETED:
        for item in assignments:
            if item.status == DeliveryAssignmentStatus.DISPATCHED.value:
                item.status = DeliveryAssignmentStatus.DELIVERED.value
    elif target_status == DeliveryBatchStatus.CANCELLED:
        for item in assignments:
            if item.status in (
                DeliveryAssignmentStatus.ASSIGNED.value,
                DeliveryAssignmentStatus.DISPATCHED.value,
            ):
                item.status = DeliveryAssignmentStatus.CANCELLED.value
                item.status_notes = reason or "Delivery batch cancelled by admin."
                item.batch_id = None
        batch.reserved_weight_kg = Decimal("0.000")
        batch.assigned_orders_count = 0

    batch.status = target_status.value
    record_audit_event(
        db,
        actor_id=actor.id,
        action="logistics.batch.status_updated",
        target_type="delivery_batch",
        target_id=batch.id,
        payload={
            "from_status": current.value,
            "to_status": target_status.value,
            "reason": reason,
            "affected_assignments": len(assignments),
        },
    )
    db.commit()
    db.refresh(batch)
    return _serialize_batch(db, batch, area)


def get_order_delivery_status(
    db: Session,
    *,
    actor: User,
    order_id: UUID,
) -> OrderDeliveryStatusResponse:
    """Return honest, role-scoped delivery status for an order (never implies unconfirmed route)."""
    order = db.get(Order, order_id)
    if order is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")

    if actor.role == UserRole.CONSUMER.value and order.consumer_id != actor.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")
    if actor.role == UserRole.FARMER.value:
        has_line = db.scalar(
            select(OrderLine.id)
            .where(OrderLine.order_id == order.id, OrderLine.farmer_id == actor.id)
            .limit(1)
        )
        if has_line is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")

    assignment = db.scalar(
        select(DeliveryAssignment).where(DeliveryAssignment.order_id == order.id)
    )
    if assignment is None:
        if order.status in (
            OrderStatus.PENDING_SIMULATED_PAYMENT.value,
            OrderStatus.CANCELLED.value,
        ):
            return OrderDeliveryStatusResponse(
                order_id=order.id,
                status=DeliveryAssignmentStatus.UNAVAILABLE,
                status_summary=(
                    "Shared delivery is unavailable until simulated payment is confirmed."
                    if order.status == OrderStatus.PENDING_SIMULATED_PAYMENT.value
                    else "Order is cancelled; shared delivery is not scheduled."
                ),
                assignment_id=None,
                batch_id=None,
                batch_code=None,
                route_label=None,
                window_start_at=None,
                window_end_at=None,
                handling_requirement=None,
                estimated_weight_kg=None,
                eligibility_reasons=[],
                status_notes=None,
                updated_at=None,
            )
        return OrderDeliveryStatusResponse(
            order_id=order.id,
            status=DeliveryAssignmentStatus.REQUESTED,
            status_summary=(
                "Not yet assigned to a shared-delivery batch. Route and window are confirmed "
                "only after admin feasibility check and assignment."
            ),
            assignment_id=None,
            batch_id=None,
            batch_code=None,
            route_label=None,
            window_start_at=None,
            window_end_at=None,
            handling_requirement=None,
            estimated_weight_kg=None,
            eligibility_reasons=[],
            status_notes=None,
            updated_at=None,
        )

    batch = db.get(DeliveryBatch, assignment.batch_id) if assignment.batch_id else None
    status_val = DeliveryAssignmentStatus(assignment.status)
    summaries: dict[DeliveryAssignmentStatus, str] = {
        DeliveryAssignmentStatus.REQUESTED: (
            "Awaiting shared-delivery batch assignment (not yet confirmed)."
        ),
        DeliveryAssignmentStatus.ELIGIBLE: "Eligible for shared delivery; awaiting assignment.",
        DeliveryAssignmentStatus.ASSIGNED: "Assigned to a confirmed shared-delivery batch.",
        DeliveryAssignmentStatus.DISPATCHED: "Dispatched on shared-delivery route.",
        DeliveryAssignmentStatus.DELIVERED: "Delivered via shared-delivery batch.",
        DeliveryAssignmentStatus.FAILED: "Delivery attempt failed; awaiting admin follow-up.",
        DeliveryAssignmentStatus.UNAVAILABLE: "Shared delivery is unavailable for this order.",
        DeliveryAssignmentStatus.CANCELLED: "Delivery assignment was cancelled.",
    }
    return OrderDeliveryStatusResponse(
        order_id=order.id,
        status=status_val,
        status_summary=summaries[status_val],
        assignment_id=assignment.id,
        batch_id=batch.id if batch else None,
        batch_code=batch.batch_code if batch else None,
        route_label=batch.route_label if batch else None,
        window_start_at=batch.window_start_at if batch else None,
        window_end_at=batch.window_end_at if batch else None,
        handling_requirement=HandlingRequirement(assignment.handling_requirement),
        estimated_weight_kg=assignment.estimated_weight_kg,
        eligibility_reasons=list(assignment.eligibility_reasons),
        status_notes=assignment.status_notes,
        updated_at=assignment.updated_at,
    )


def _pick_best_address(addresses: list[Address]) -> Address | None:
    """Prefer default address with coordinates, then any geo-tagged address, then default."""
    if not addresses:
        return None
    for addr in addresses:
        if addr.is_default and addr.latitude is not None and addr.longitude is not None:
            return addr
    for addr in addresses:
        if addr.latitude is not None and addr.longitude is not None:
            return addr
    for addr in addresses:
        if addr.is_default:
            return addr
    return addresses[0]


def _extract_snapshot_float(snapshot: dict[str, object], key: str) -> float | None:
    raw = snapshot.get(key)
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw)
        except ValueError:
            return None
    return None


def _format_area_summary(
    *,
    city: object = None,
    district: object = None,
    state: object = None,
    postal_code: object = None,
) -> str:
    parts = [str(p).strip() for p in (city, district, state) if p and str(p).strip()]
    base = ", ".join(parts) if parts else "Area not specified"
    if postal_code and str(postal_code).strip():
        return f"{base} ({str(postal_code).strip()})"
    return base


def get_batch_dispatch_map(db: Session, *, batch_id: UUID) -> BatchDispatchMapResponse:
    """Assemble admin-only pickup and dropoff stop coordinates for a shared-delivery batch.

    Privacy & truthfulness invariants:
    - Route is strictly admin-only; exact farm coordinates must never be exposed publicly.
    - Coordinates come solely from stored farm pickup addresses and order delivery snapshots
      (`is_live_tracking = False`), never live GPS vehicle telemetry.
    """
    batch = db.get(DeliveryBatch, batch_id)
    if batch is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Delivery batch not found.")

    area = db.get(ServiceArea, batch.service_area_id)
    if area is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Service area not found.")

    assignments = list(
        db.scalars(
            select(DeliveryAssignment)
            .where(
                DeliveryAssignment.batch_id == batch.id,
                DeliveryAssignment.status != DeliveryAssignmentStatus.CANCELLED.value,
            )
            .order_by(DeliveryAssignment.created_at.asc())
        ).all()
    )

    order_ids = [a.order_id for a in assignments]
    orders_by_id: dict[UUID, Order] = {}
    lines_by_order: dict[UUID, list[OrderLine]] = {}
    farmer_order_map: dict[UUID, list[UUID]] = {}

    if order_ids:
        for order in db.scalars(select(Order).where(Order.id.in_(order_ids))).all():
            orders_by_id[order.id] = order

        for line in db.scalars(select(OrderLine).where(OrderLine.order_id.in_(order_ids))).all():
            lines_by_order.setdefault(line.order_id, []).append(line)
            farmer_orders = farmer_order_map.setdefault(line.farmer_id, [])
            if line.order_id not in farmer_orders:
                farmer_orders.append(line.order_id)

    farmer_ids = list(farmer_order_map.keys())
    consumer_ids = list({o.consumer_id for o in orders_by_id.values()})
    all_user_ids = list({*farmer_ids, *consumer_ids})

    addresses_by_user: dict[UUID, list[Address]] = {}
    if all_user_ids:
        for addr in db.scalars(
            select(Address)
            .where(Address.user_id.in_(all_user_ids))
            .order_by(Address.is_default.desc(), Address.created_at.asc())
        ).all():
            addresses_by_user.setdefault(addr.user_id, []).append(addr)

    farmer_profiles: dict[UUID, Profile] = {}
    if farmer_ids:
        for farmer_prof in db.scalars(select(Profile).where(Profile.user_id.in_(farmer_ids))).all():
            farmer_profiles[farmer_prof.user_id] = farmer_prof

    pickup_stops: list[BatchMapStop] = []
    for farmer_id in sorted(farmer_ids, key=str):
        best_addr = _pick_best_address(addresses_by_user.get(farmer_id, []))
        profile_row = farmer_profiles.get(farmer_id)
        display_name = (
            (profile_row.farm_name if profile_row and profile_row.farm_name else None)
            or (profile_row.full_name if profile_row and profile_row.full_name else None)
            or f"Farmer {str(farmer_id)[:8]}"
        )
        lat = float(best_addr.latitude) if best_addr and best_addr.latitude is not None else None
        lng = float(best_addr.longitude) if best_addr and best_addr.longitude is not None else None
        area_summary = (
            _format_area_summary(
                city=best_addr.city,
                district=best_addr.district,
                state=best_addr.state,
                postal_code=best_addr.postal_code,
            )
            if best_addr
            else "No farm pickup address saved"
        )
        pickup_stops.append(
            BatchMapStop(
                stop_type="pickup",
                stop_id=farmer_id,
                label=f"Pickup · {display_name}",
                area_summary=area_summary,
                latitude=lat,
                longitude=lng,
                has_coordinates=(lat is not None and lng is not None),
                related_order_ids=farmer_order_map[farmer_id],
            )
        )

    dropoff_stops: list[BatchMapStop] = []
    for assignment in assignments:
        assigned_order = orders_by_id.get(assignment.order_id)
        if assigned_order is None:
            continue
        snap = dict(assigned_order.delivery_address_snapshot)
        lat = _extract_snapshot_float(snap, "latitude")
        lng = _extract_snapshot_float(snap, "longitude")

        if lat is None or lng is None:
            fallback_addr = _pick_best_address(
                addresses_by_user.get(assigned_order.consumer_id, [])
            )
            if (
                fallback_addr is not None
                and fallback_addr.latitude is not None
                and fallback_addr.longitude is not None
            ):
                lat = float(fallback_addr.latitude)
                lng = float(fallback_addr.longitude)

        snap_label = str(snap.get("label") or "").strip()
        short_id = str(assigned_order.id)[:8]
        label = (
            f"Dropoff · Order #{short_id} ({snap_label})"
            if snap_label
            else f"Dropoff · Order #{short_id}"
        )
        dropoff_stops.append(
            BatchMapStop(
                stop_type="dropoff",
                stop_id=assigned_order.id,
                label=label,
                area_summary=_format_area_summary(
                    city=snap.get("city"),
                    district=snap.get("district"),
                    state=snap.get("state"),
                    postal_code=snap.get("postal_code"),
                ),
                latitude=lat,
                longitude=lng,
                has_coordinates=(lat is not None and lng is not None),
                related_order_ids=[assigned_order.id],
                estimated_weight_kg=assignment.estimated_weight_kg,
            )
        )

    all_stops = [*pickup_stops, *dropoff_stops]
    mapped_count = sum(1 for s in all_stops if s.has_coordinates)
    unmapped_count = len(all_stops) - mapped_count

    return BatchDispatchMapResponse(
        batch_id=batch.id,
        batch_code=batch.batch_code,
        route_label=batch.route_label,
        service_area_name=area.name,
        service_area_district=area.district,
        service_area_state=area.state,
        status=DeliveryBatchStatus(batch.status),
        pickup_stops=pickup_stops,
        dropoff_stops=dropoff_stops,
        mapped_stops_count=mapped_count,
        unmapped_stops_count=unmapped_count,
        is_live_tracking=False,
        coordinate_source_note=(
            "Pins show saved farm pickup addresses and order delivery coordinates for admin "
            "coordination only. This is not live vehicle GPS tracking."
        ),
    )
