"""Cart, Order, and immutable OrderLine models.

Domain invariants:
- Money amounts (`subtotal_minor`, `total_minor`, `unit_price_minor_snapshot`,
  `line_total_minor`) are strictly positive integer minor units (`> 0`) plus a
  3-letter ISO-4217 currency code. Never use binary floating point for money.
- `OrderLine` snapshots title, product name, unit, unit price, and seller at checkout
  time so later listing edits never mutate historical orders.
- `(consumer_id, idempotency_key)` is unique on `orders` to make checkout safely idempotent.
- Orders are never hard-deleted; cancellations use explicit status transitions and
  record actor, timestamp, and reason.
"""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.domains.products.models import ProduceUnit


class OrderStatus(StrEnum):
    """Explicit order lifecycle states."""

    PENDING_SIMULATED_PAYMENT = "pending_simulated_payment"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    READY_FOR_PICKUP_OR_DELIVERY = "ready_for_pickup_or_delivery"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


_VALID_ORDER_STATUSES_SQL = ", ".join(f"'{s.value}'" for s in OrderStatus)
_VALID_UNITS_SQL = ", ".join(f"'{u.value}'" for u in ProduceUnit)


class Cart(Base):
    """One active shopping cart per consumer."""

    __tablename__ = "carts"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    consumer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class CartItem(Base):
    """Line item in a consumer's active cart."""

    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="positive_quantity"),
        UniqueConstraint("cart_id", "listing_id", name="uq_cart_items_cart_listing"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    cart_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("listings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class Order(Base):
    """Consumer order with immutable address snapshot and idempotency key."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("subtotal_minor > 0", name="positive_subtotal_minor"),
        CheckConstraint("total_minor > 0", name="positive_total_minor"),
        CheckConstraint("length(currency) = 3", name="valid_currency_code"),
        CheckConstraint(f"status IN ({_VALID_ORDER_STATUSES_SQL})", name="valid_status"),
        UniqueConstraint(
            "consumer_id",
            "idempotency_key",
            name="uq_orders_consumer_idempotency_key",
        ),
        Index("ix_orders_consumer_created", "consumer_id", "created_at"),
        Index("ix_orders_status_created", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    consumer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=OrderStatus.PENDING_SIMULATED_PAYMENT.value,
        index=True,
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    subtotal_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    total_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_address_snapshot: Mapped[dict[str, object]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=dict,
    )
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class OrderLine(Base):
    """Immutable snapshot of a single produce listing at checkout time."""

    __tablename__ = "order_lines"
    __table_args__ = (
        CheckConstraint("unit_price_minor_snapshot > 0", name="positive_unit_price_minor"),
        CheckConstraint("quantity > 0", name="positive_quantity"),
        CheckConstraint("line_total_minor > 0", name="positive_line_total_minor"),
        CheckConstraint("length(currency) = 3", name="valid_currency_code"),
        CheckConstraint(f"unit_snapshot IN ({_VALID_UNITS_SQL})", name="valid_unit_snapshot"),
        Index("ix_order_lines_farmer_created", "farmer_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("listings.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    farmer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    listing_title_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    unit_snapshot: Mapped[str] = mapped_column(String(24), nullable=False)
    unit_price_minor_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    line_total_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
