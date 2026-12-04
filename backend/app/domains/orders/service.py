"""Transactional service layer for Cart, Idempotent Checkout, and Order Lifecycle.

Domain invariants:
- Checkout is atomic: all cart items are validated for eligibility & stock, inventory is
  reserved (`available_quantity -= qty`, `reserved_quantity += qty`), immutable `Order` and
  `OrderLine` snapshots + `SimulatedPaymentIntent` are created, and cart is cleared in one
  database transaction.
- Repeat checkout with the same `(consumer_id, idempotency_key)` returns the existing order
  without double-reserving stock.
- Farmers only see their own `OrderLine` entries on orders containing their listings.
- Cancellations atomically restock inventory and transition the simulated payment intent
  (`simulated_cancelled` or `simulated_refunded`) with an immutable `AuditEvent`.
"""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.core.pagination import decode_timestamp_cursor, encode_timestamp_cursor
from app.domains.auth.models import User, UserRole
from app.domains.orders.models import Cart, CartItem, Order, OrderLine, OrderStatus
from app.domains.orders.schemas import (
    CartItemResponse,
    CartResponse,
    CheckoutRequest,
    OrderLineResponse,
    OrderListResponse,
    OrderResponse,
    SimulatedPaymentSummary,
)
from app.domains.orders.state_machine import (
    compute_line_total_minor,
    validate_order_transition,
)
from app.domains.payments.models import (
    SIMULATED_PAYMENT_DISCLAIMER,
    SimulatedPaymentAttempt,
    SimulatedPaymentIntent,
    SimulatedPaymentStatus,
)
from app.domains.payments.state_machine import validate_simulated_payment_transition
from app.domains.products.models import (
    Listing,
    ListingAvailabilityStatus,
    ListingInventory,
    ListingModerationStatus,
    ProduceUnit,
    Product,
)
from app.domains.users.models import Address


def _is_listing_eligible(listing: Listing, product: Product, inventory: ListingInventory) -> bool:
    return (
        listing.moderation_status == ListingModerationStatus.APPROVED.value
        and listing.availability_status == ListingAvailabilityStatus.AVAILABLE.value
        and product.is_active
        and inventory.available_quantity > Decimal("0")
    )


def _get_or_create_cart(db: Session, consumer_id: UUID) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.consumer_id == consumer_id))
    if cart is None:
        cart = Cart(consumer_id=consumer_id)
        db.add(cart)
        db.flush()
    return cart


def get_consumer_cart(db: Session, *, consumer: User) -> CartResponse:
    """Return the consumer's current cart with live eligibility and subtotal."""
    cart = db.scalar(select(Cart).where(Cart.consumer_id == consumer.id))
    if cart is None:
        return CartResponse(items=[], subtotal_minor=0, currency="INR")

    rows = list(
        db.execute(
            select(CartItem, Listing, Product, ListingInventory)
            .join(Listing, CartItem.listing_id == Listing.id)
            .join(Product, Listing.product_id == Product.id)
            .join(ListingInventory, ListingInventory.listing_id == Listing.id)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.created_at.asc(), CartItem.id.asc())
        ).all()
    )

    items: list[CartItemResponse] = []
    subtotal = 0
    currency = "INR"
    for cart_item, listing, product, inventory in rows:
        currency = listing.currency
        line_total = compute_line_total_minor(listing.price_minor, cart_item.quantity)
        subtotal += line_total
        items.append(
            CartItemResponse(
                listing_id=listing.id,
                title=listing.title,
                product_name=product.name,
                unit=ProduceUnit(listing.unit),
                unit_price_minor=listing.price_minor,
                currency=listing.currency,
                quantity=cart_item.quantity,
                line_total_minor=line_total,
                available_quantity=inventory.available_quantity,
                is_eligible=_is_listing_eligible(listing, product, inventory)
                and inventory.available_quantity >= cart_item.quantity,
                location_label=listing.location_label,
            )
        )

    return CartResponse(items=items, subtotal_minor=subtotal, currency=currency)


def upsert_cart_item(
    db: Session,
    *,
    consumer: User,
    listing_id: UUID,
    quantity: Decimal,
) -> CartResponse:
    """Add or replace a listing's quantity in the consumer's cart after eligibility check."""
    row = db.execute(
        select(Listing, Product, ListingInventory)
        .join(Product, Listing.product_id == Product.id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .where(Listing.id == listing_id)
    ).first()
    if row is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Listing not found.")

    listing, product, inventory = row
    if not _is_listing_eligible(listing, product, inventory):
        raise AppError(
            status_code=409,
            code="LISTING_UNAVAILABLE",
            message="This listing is not currently eligible for ordering.",
        )
    if quantity > inventory.available_quantity:
        raise AppError(
            status_code=409,
            code="INSUFFICIENT_STOCK",
            message=(
                f"Requested quantity ({quantity}) exceeds available stock "
                f"({inventory.available_quantity} {listing.unit})."
            ),
        )

    cart = _get_or_create_cart(db, consumer.id)
    existing = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.listing_id == listing_id,
        )
    )
    if existing is None:
        db.add(CartItem(cart_id=cart.id, listing_id=listing_id, quantity=quantity))
    else:
        existing.quantity = quantity
    db.commit()
    return get_consumer_cart(db, consumer=consumer)


def remove_cart_item(db: Session, *, consumer: User, listing_id: UUID) -> CartResponse:
    """Remove a single listing from the consumer's cart."""
    cart = db.scalar(select(Cart).where(Cart.consumer_id == consumer.id))
    if cart is not None:
        db.execute(
            delete(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.listing_id == listing_id,
            )
        )
        db.commit()
    return get_consumer_cart(db, consumer=consumer)


def clear_cart(db: Session, *, consumer: User) -> CartResponse:
    """Remove all items from the consumer's cart."""
    cart = db.scalar(select(Cart).where(Cart.consumer_id == consumer.id))
    if cart is not None:
        db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        db.commit()
    return CartResponse(items=[], subtotal_minor=0, currency="INR")


def serialize_order(
    db: Session,
    order: Order,
    *,
    farmer_scope_id: UUID | None = None,
) -> OrderResponse:
    """Serialize an order with its immutable lines (optionally scoped to one farmer) & payment."""
    line_stmt = (
        select(OrderLine)
        .where(OrderLine.order_id == order.id)
        .order_by(OrderLine.created_at.asc(), OrderLine.id.asc())
    )
    if farmer_scope_id is not None:
        line_stmt = line_stmt.where(OrderLine.farmer_id == farmer_scope_id)
    lines = list(db.scalars(line_stmt).all())

    intent = db.scalar(
        select(SimulatedPaymentIntent).where(SimulatedPaymentIntent.order_id == order.id)
    )
    payment_summary = (
        SimulatedPaymentSummary(
            intent_id=intent.id,
            status=SimulatedPaymentStatus(intent.status),
            is_simulated=intent.is_simulated,
            amount_minor=intent.amount_minor,
            currency=intent.currency,
            receipt_code=intent.receipt_code,
            disclaimer_text=intent.disclaimer_text,
        )
        if intent is not None
        else None
    )

    return OrderResponse(
        id=order.id,
        consumer_id=order.consumer_id,
        idempotency_key=order.idempotency_key,
        status=OrderStatus(order.status),
        currency=order.currency,
        subtotal_minor=order.subtotal_minor,
        total_minor=order.total_minor,
        delivery_address_snapshot=dict(order.delivery_address_snapshot),
        cancellation_reason=order.cancellation_reason,
        cancelled_at=order.cancelled_at,
        created_at=order.created_at,
        updated_at=order.updated_at,
        lines=[
            OrderLineResponse(
                id=line.id,
                listing_id=line.listing_id,
                farmer_id=line.farmer_id,
                product_id=line.product_id,
                listing_title_snapshot=line.listing_title_snapshot,
                product_name_snapshot=line.product_name_snapshot,
                unit_snapshot=ProduceUnit(line.unit_snapshot),
                unit_price_minor_snapshot=line.unit_price_minor_snapshot,
                quantity=line.quantity,
                line_total_minor=line.line_total_minor,
                currency=line.currency,
            )
            for line in lines
        ],
        simulated_payment=payment_summary,
    )


def checkout_cart(
    db: Session,
    *,
    consumer: User,
    payload: CheckoutRequest,
) -> OrderResponse:
    """Atomically reserve stock, snapshot order lines, create simulated payment, and clear cart."""
    existing_order = db.scalar(
        select(Order).where(
            Order.consumer_id == consumer.id,
            Order.idempotency_key == payload.idempotency_key,
        )
    )
    if existing_order is not None:
        return serialize_order(db, existing_order)

    address = db.get(Address, payload.address_id)
    if address is None or address.user_id != consumer.id:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Delivery address not found for your account.",
        )

    cart = db.scalar(select(Cart).where(Cart.consumer_id == consumer.id))
    if cart is None:
        raise AppError(status_code=422, code="VALIDATION_ERROR", message="Your cart is empty.")

    cart_items = list(
        db.scalars(
            select(CartItem).where(CartItem.cart_id == cart.id).order_by(CartItem.listing_id.asc())
        ).all()
    )
    if not cart_items:
        raise AppError(status_code=422, code="VALIDATION_ERROR", message="Your cart is empty.")

    is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"
    order_lines_to_add: list[OrderLine] = []
    subtotal_minor = 0
    currency: str | None = None

    for item in cart_items:
        inv_stmt = select(ListingInventory).where(ListingInventory.listing_id == item.listing_id)
        if is_postgres:
            inv_stmt = inv_stmt.with_for_update()
        inventory = db.scalar(inv_stmt)
        listing = db.get(Listing, item.listing_id)
        product = db.get(Product, listing.product_id) if listing is not None else None

        if listing is None or product is None or inventory is None:
            raise AppError(
                status_code=409,
                code="LISTING_UNAVAILABLE",
                message="A listing in your cart is no longer available.",
            )
        if not _is_listing_eligible(listing, product, inventory):
            raise AppError(
                status_code=409,
                code="LISTING_UNAVAILABLE",
                message=f"Listing '{listing.title}' is no longer eligible for ordering.",
            )
        if inventory.available_quantity < item.quantity:
            raise AppError(
                status_code=409,
                code="INSUFFICIENT_STOCK",
                message=(
                    f"Insufficient stock for '{listing.title}'. "
                    f"Available: {inventory.available_quantity} {listing.unit}."
                ),
            )
        if currency is None:
            currency = listing.currency
        elif currency != listing.currency:
            raise AppError(
                status_code=422,
                code="VALIDATION_ERROR",
                message="All items in a single checkout must share the same currency.",
            )

        inventory.available_quantity = inventory.available_quantity - item.quantity
        inventory.reserved_quantity = inventory.reserved_quantity + item.quantity

        line_total = compute_line_total_minor(listing.price_minor, item.quantity)
        subtotal_minor += line_total
        order_lines_to_add.append(
            OrderLine(
                listing_id=listing.id,
                farmer_id=listing.farmer_id,
                product_id=product.id,
                listing_title_snapshot=listing.title,
                product_name_snapshot=product.name,
                unit_snapshot=listing.unit,
                unit_price_minor_snapshot=listing.price_minor,
                quantity=item.quantity,
                line_total_minor=line_total,
                currency=listing.currency,
            )
        )

    address_snapshot: dict[str, object] = {
        "label": address.label,
        "line1": address.line1,
        "line2": address.line2,
        "city": address.city,
        "district": address.district,
        "state": address.state,
        "postal_code": address.postal_code,
        "latitude": float(address.latitude) if address.latitude is not None else None,
        "longitude": float(address.longitude) if address.longitude is not None else None,
    }

    order = Order(
        consumer_id=consumer.id,
        idempotency_key=payload.idempotency_key,
        status=OrderStatus.PENDING_SIMULATED_PAYMENT.value,
        currency=currency or "INR",
        subtotal_minor=subtotal_minor,
        total_minor=subtotal_minor,
        delivery_address_snapshot=address_snapshot,
    )
    db.add(order)
    db.flush()

    for line in order_lines_to_add:
        line.order_id = order.id
        db.add(line)

    intent = SimulatedPaymentIntent(
        order_id=order.id,
        consumer_id=consumer.id,
        amount_minor=order.total_minor,
        currency=order.currency,
        status=SimulatedPaymentStatus.SIMULATED_PENDING.value,
        is_simulated=True,
        disclaimer_text=SIMULATED_PAYMENT_DISCLAIMER,
    )
    db.add(intent)
    db.flush()

    db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))

    record_audit_event(
        db,
        actor_id=consumer.id,
        action="order.created",
        target_type="order",
        target_id=order.id,
        payload={
            "idempotency_key": order.idempotency_key,
            "total_minor": order.total_minor,
            "currency": order.currency,
            "line_count": len(order_lines_to_add),
            "simulated_payment_intent_id": str(intent.id),
        },
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


def list_orders(
    db: Session,
    *,
    actor: User,
    status_filter: OrderStatus | None = None,
    limit: int = 20,
    cursor: str | None = None,
) -> OrderListResponse:
    """List cursor-paginated orders according to role visibility."""
    stmt = select(Order)
    farmer_scope: UUID | None = None

    if actor.role == UserRole.CONSUMER.value:
        stmt = stmt.where(Order.consumer_id == actor.id)
    elif actor.role == UserRole.FARMER.value:
        farmer_scope = actor.id
        farmer_order_ids = select(OrderLine.order_id).where(OrderLine.farmer_id == actor.id)
        stmt = stmt.where(Order.id.in_(farmer_order_ids))

    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter.value)

    if cursor is not None:
        cursor_created_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                Order.created_at < cursor_created_at,
                and_(Order.created_at == cursor_created_at, Order.id < cursor_id),
            )
        )

    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc()).limit(limit + 1)
    rows = list(db.scalars(stmt).all())
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    next_cursor = (
        encode_timestamp_cursor(created_at=page_rows[-1].created_at, item_id=page_rows[-1].id)
        if has_more and page_rows
        else None
    )
    return OrderListResponse(
        items=[serialize_order(db, order, farmer_scope_id=farmer_scope) for order in page_rows],
        next_cursor=next_cursor,
    )


def _get_authorized_order(db: Session, *, actor: User, order_id: UUID) -> tuple[Order, UUID | None]:
    order = db.get(Order, order_id)
    if order is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")

    if actor.role == UserRole.ADMIN.value:
        return order, None
    if actor.role == UserRole.CONSUMER.value:
        if order.consumer_id != actor.id:
            raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")
        return order, None

    has_farmer_line = db.scalar(
        select(OrderLine.id)
        .where(OrderLine.order_id == order.id, OrderLine.farmer_id == actor.id)
        .limit(1)
    )
    if has_farmer_line is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Order not found.")
    return order, actor.id


def get_order_detail(db: Session, *, actor: User, order_id: UUID) -> OrderResponse:
    order, farmer_scope = _get_authorized_order(db, actor=actor, order_id=order_id)
    return serialize_order(db, order, farmer_scope_id=farmer_scope)


def transition_order_status(
    db: Session,
    *,
    actor: User,
    order_id: UUID,
    target_status: OrderStatus,
) -> OrderResponse:
    """Advance an order through authorized fulfillment transitions."""
    if target_status == OrderStatus.CANCELLED:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Use the /cancel endpoint with a reason to cancel an order.",
        )
    if target_status == OrderStatus.CONFIRMED:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Orders are confirmed only through simulated payment confirmation.",
        )

    order, farmer_scope = _get_authorized_order(db, actor=actor, order_id=order_id)
    current_status = OrderStatus(order.status)
    validate_order_transition(current_status, target_status, actor_role=UserRole(actor.role))

    order.status = target_status.value
    record_audit_event(
        db,
        actor_id=actor.id,
        action="order.status_transitioned",
        target_type="order",
        target_id=order.id,
        payload={"from_status": current_status.value, "to_status": target_status.value},
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order, farmer_scope_id=farmer_scope)


def cancel_order(
    db: Session,
    *,
    actor: User,
    order_id: UUID,
    reason: str,
) -> OrderResponse:
    """Cancel an order, restock inventory atomically, and update simulated payment state."""
    order, farmer_scope = _get_authorized_order(db, actor=actor, order_id=order_id)
    current_status = OrderStatus(order.status)
    validate_order_transition(
        current_status,
        OrderStatus.CANCELLED,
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
        if inventory is None:
            continue
        if current_status == OrderStatus.PENDING_SIMULATED_PAYMENT:
            inventory.reserved_quantity = max(
                Decimal("0.000"),
                inventory.reserved_quantity - line.quantity,
            )
        inventory.available_quantity = inventory.available_quantity + line.quantity

    intent = db.scalar(
        select(SimulatedPaymentIntent).where(SimulatedPaymentIntent.order_id == order.id)
    )
    if intent is not None:
        current_pay = SimulatedPaymentStatus(intent.status)
        if current_pay in (
            SimulatedPaymentStatus.SIMULATED_PENDING,
            SimulatedPaymentStatus.SIMULATED_FAILED,
        ):
            target_pay = SimulatedPaymentStatus.SIMULATED_CANCELLED
            validate_simulated_payment_transition(current_pay, target_pay)
            intent.status = target_pay.value
            db.add(
                SimulatedPaymentAttempt(
                    intent_id=intent.id,
                    outcome=target_pay.value,
                    is_simulated=True,
                    failure_reason=reason,
                    actor_id=actor.id,
                )
            )
        elif current_pay == SimulatedPaymentStatus.SIMULATED_SUCCEEDED:
            target_pay = SimulatedPaymentStatus.SIMULATED_REFUNDED
            validate_simulated_payment_transition(current_pay, target_pay)
            intent.status = target_pay.value
            db.add(
                SimulatedPaymentAttempt(
                    intent_id=intent.id,
                    outcome=target_pay.value,
                    is_simulated=True,
                    failure_reason=reason,
                    actor_id=actor.id,
                )
            )

    order.status = OrderStatus.CANCELLED.value
    order.cancellation_reason = reason
    order.cancelled_by_user_id = actor.id
    order.cancelled_at = datetime.now(UTC)

    record_audit_event(
        db,
        actor_id=actor.id,
        action="order.cancelled",
        target_type="order",
        target_id=order.id,
        payload={
            "previous_status": current_status.value,
            "reason": reason,
            "restocked_lines": len(lines),
        },
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order, farmer_scope_id=farmer_scope)
