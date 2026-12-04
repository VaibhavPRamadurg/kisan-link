"""API routes for Admin Shared-Delivery Operations and Role-Scoped Delivery Tracking."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.logistics.models import DeliveryBatchStatus
from app.domains.logistics.schemas import (
    AssignmentUnassignRequest,
    BatchDispatchMapResponse,
    BatchOrderCheckRequest,
    BatchStatusUpdateRequest,
    DeliveryAssignmentSummary,
    DeliveryBatchCreateRequest,
    DeliveryBatchListResponse,
    DeliveryBatchResponse,
    EligibilityCheckResponse,
    OrderDeliveryStatusResponse,
    ServiceAreaCreateRequest,
    ServiceAreaListResponse,
    ServiceAreaResponse,
)
from app.domains.logistics.service import (
    assign_order_to_batch,
    check_order_batch_eligibility,
    create_delivery_batch,
    create_service_area,
    get_batch_dispatch_map,
    get_order_delivery_status,
    list_delivery_batches,
    list_service_areas,
    unassign_order_from_batch,
    update_batch_status,
)

router = APIRouter(tags=["logistics"])


@router.post(
    "/admin/logistics/service-areas",
    response_model=ServiceAreaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a shared-delivery service area (Admin only)",
)
def admin_create_service_area(
    payload: ServiceAreaCreateRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> ServiceAreaResponse:
    area = create_service_area(db, actor=admin_user, payload=payload)
    return ServiceAreaResponse.model_validate(area)


@router.get(
    "/admin/logistics/service-areas",
    response_model=ServiceAreaListResponse,
    summary="List shared-delivery service areas (Admin only)",
)
def admin_list_service_areas(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    active_only: Annotated[bool, Query()] = False,
) -> ServiceAreaListResponse:
    areas = list_service_areas(db, active_only=active_only)
    return ServiceAreaListResponse(
        items=[ServiceAreaResponse.model_validate(item) for item in areas]
    )


@router.post(
    "/admin/logistics/batches",
    response_model=DeliveryBatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a shared-delivery batch with explicit capacity and window (Admin only)",
)
def admin_create_delivery_batch(
    payload: DeliveryBatchCreateRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryBatchResponse:
    return create_delivery_batch(db, actor=admin_user, payload=payload)


@router.get(
    "/admin/logistics/batches",
    response_model=DeliveryBatchListResponse,
    summary="List shared-delivery batches and their assignments (Admin only)",
)
def admin_list_delivery_batches(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[DeliveryBatchStatus | None, Query(alias="status")] = None,
) -> DeliveryBatchListResponse:
    items = list_delivery_batches(db, status_filter=status_filter)
    return DeliveryBatchListResponse(items=items)


@router.get(
    "/admin/logistics/batches/{batch_id}/map",
    response_model=BatchDispatchMapResponse,
    summary="Get stored pickup & dropoff coordinates for a shared-delivery batch (Admin only)",
)
def admin_get_batch_dispatch_map(
    batch_id: UUID,
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> BatchDispatchMapResponse:
    return get_batch_dispatch_map(db, batch_id=batch_id)


@router.post(
    "/admin/logistics/batches/{batch_id}/check-order",
    response_model=EligibilityCheckResponse,
    summary="Dry-run shared-delivery feasibility rules for an order (Admin only)",
)
def admin_check_order_eligibility(
    batch_id: UUID,
    payload: BatchOrderCheckRequest,
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> EligibilityCheckResponse:
    return check_order_batch_eligibility(db, batch_id=batch_id, payload=payload)


@router.post(
    "/admin/logistics/batches/{batch_id}/assign",
    response_model=DeliveryBatchResponse,
    summary="Assign an eligible order to a shared-delivery batch (Admin only, audited)",
)
def admin_assign_order_to_batch(
    batch_id: UUID,
    payload: BatchOrderCheckRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryBatchResponse:
    return assign_order_to_batch(db, actor=admin_user, batch_id=batch_id, payload=payload)


@router.post(
    "/admin/logistics/batches/{batch_id}/status",
    response_model=DeliveryBatchResponse,
    summary="Advance shared-delivery batch status (Admin only, audited)",
)
def admin_update_batch_status(
    batch_id: UUID,
    payload: BatchStatusUpdateRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryBatchResponse:
    return update_batch_status(
        db,
        actor=admin_user,
        batch_id=batch_id,
        target_status=payload.target_status,
        reason=payload.reason,
    )


@router.post(
    "/admin/logistics/assignments/{assignment_id}/unassign",
    response_model=DeliveryAssignmentSummary,
    summary="Unassign an order from its delivery batch and release capacity (Admin only, audited)",
)
def admin_unassign_order(
    assignment_id: UUID,
    payload: AssignmentUnassignRequest,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> DeliveryAssignmentSummary:
    return unassign_order_from_batch(
        db,
        actor=admin_user,
        assignment_id=assignment_id,
        reason=payload.reason,
    )


@router.get(
    "/orders/{order_id}/delivery",
    response_model=OrderDeliveryStatusResponse,
    summary="Get honest shared-delivery status for an order (owner, fulfilling farmer, or admin)",
)
def get_order_delivery_route(
    order_id: UUID,
    actor: Annotated[
        User,
        Depends(require_roles(UserRole.CONSUMER, UserRole.FARMER, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> OrderDeliveryStatusResponse:
    return get_order_delivery_status(db, actor=actor, order_id=order_id)
