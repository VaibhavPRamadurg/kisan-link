"""API routes for Consumer Cart, Idempotent Checkout, and Role-Scoped Orders."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.orders.models import OrderStatus
from app.domains.orders.schemas import (
    CartItemQuantityUpdateRequest,
    CartItemUpsertRequest,
    CartResponse,
    CheckoutRequest,
    OrderCancelRequest,
    OrderListResponse,
    OrderResponse,
    OrderTransitionRequest,
)
from app.domains.orders.service import (
    cancel_order,
    checkout_cart,
    clear_cart,
    get_consumer_cart,
    get_order_detail,
    list_orders,
    remove_cart_item,
    transition_order_status,
    upsert_cart_item,
)

router = APIRouter(tags=["orders"])


@router.get("/cart", response_model=CartResponse, summary="Get current consumer cart")
def get_cart_route(
    consumer: Annotated[User, Depends(require_roles(UserRole.CONSUMER))],
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return get_consumer_cart(db, consumer=consumer)


@router.post(
    "/cart/items",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Add or update a produce listing in the consumer cart",
)
def add_cart_item_route(
    payload: CartItemUpsertRequest,
    consumer: Annotated[User, Depends(require_roles(UserRole.CONSUMER))],
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return upsert_cart_item(
        db,
        consumer=consumer,
        listing_id=payload.listing_id,
        quantity=payload.quantity,
    )


@router.patch(
    "/cart/items/{listing_id}",
    response_model=CartResponse,
    summary="Update quantity for a cart item",
)
def update_cart_item_route(
    listing_id: UUID,
    payload: CartItemQuantityUpdateRequest,
    consumer: Annotated[User, Depends(require_roles(UserRole.CONSUMER))],
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return upsert_cart_item(
        db,
        consumer=consumer,
        listing_id=listing_id,
        quantity=payload.quantity,
    )


@router.delete(
    "/cart/items/{listing_id}",
    response_model=CartResponse,
    summary="Remove a listing from the consumer cart",
)
def delete_cart_item_route(
    listing_id: UUID,
    consumer: Annotated[User, Depends(require_roles(UserRole.CONSUMER))],
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return remove_cart_item(db, consumer=consumer, listing_id=listing_id)


@router.delete("/cart", response_model=CartResponse, summary="Clear the consumer cart")
def clear_cart_route(
    consumer: Annotated[User, Depends(require_roles(UserRole.CONSUMER))],
    db: Annotated[Session, Depends(get_db)],
) -> CartResponse:
    return clear_cart(db, consumer=consumer)


@router.post(
    "/orders/checkout",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Transactional, idempotent cart checkout (creates simulated payment intent)",
    description=(
        "Reserves inventory atomically, snapshots listing prices/titles/units and delivery "
        "address, creates a clearly labelled `simulated_pending` payment intent, and clears "
        "the cart. Repeating with the same `idempotency_key` safely returns the existing order."
    ),
)
def checkout_route(
    payload: CheckoutRequest,
    consumer: Annotated[User, Depends(require_roles(UserRole.CONSUMER))],
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return checkout_cart(db, consumer=consumer, payload=payload)


@router.get(
    "/orders",
    response_model=OrderListResponse,
    summary="List orders scoped by caller role (consumer own, farmer lines, admin all)",
)
def list_orders_route(
    actor: Annotated[
        User, Depends(require_roles(UserRole.CONSUMER, UserRole.FARMER, UserRole.ADMIN))
    ],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query()] = None,
) -> OrderListResponse:
    return list_orders(
        db,
        actor=actor,
        status_filter=status_filter,
        limit=limit,
        cursor=cursor,
    )


@router.get(
    "/orders/{order_id}",
    response_model=OrderResponse,
    summary="Get order detail (authorized owner, fulfilling farmer, or admin)",
)
def get_order_route(
    order_id: UUID,
    actor: Annotated[
        User, Depends(require_roles(UserRole.CONSUMER, UserRole.FARMER, UserRole.ADMIN))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return get_order_detail(db, actor=actor, order_id=order_id)


@router.post(
    "/orders/{order_id}/transition",
    response_model=OrderResponse,
    summary="Advance order fulfillment status (farmer or admin only)",
)
def transition_order_route(
    order_id: UUID,
    payload: OrderTransitionRequest,
    actor: Annotated[User, Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return transition_order_status(
        db,
        actor=actor,
        order_id=order_id,
        target_status=payload.target_status,
    )


@router.post(
    "/orders/{order_id}/cancel",
    response_model=OrderResponse,
    summary="Cancel order and restock inventory (consumer before prep, or admin with reason)",
)
def cancel_order_route(
    order_id: UUID,
    payload: OrderCancelRequest,
    actor: Annotated[User, Depends(require_roles(UserRole.CONSUMER, UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> OrderResponse:
    return cancel_order(db, actor=actor, order_id=order_id, reason=payload.reason)
