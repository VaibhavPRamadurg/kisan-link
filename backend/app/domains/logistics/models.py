"""Service areas, shared-delivery batches, and order delivery assignment models.

Domain invariants:
- Shared-delivery batches enforce positive weight and order-count capacity limits
  (`0 <= reserved_weight_kg <= max_weight_kg`, `0 <= assigned_orders_count <= max_orders`)
  and valid delivery windows (`window_end_at > window_start_at`).
- Each order has at most one `DeliveryAssignment` row (`unique=True` on `order_id`),
  acting as an assignment lock to prevent double-batching.
- Every assignment records transparent `eligibility_reasons` and an explicit status
  (`requested`, `eligible`, `assigned`, `dispatched`, `delivered`, `failed`,
  `unavailable`, `cancelled`) — never implying a confirmed route before assignment.
"""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class HandlingRequirement(StrEnum):
    """Produce handling class enforced during shared-delivery batching."""

    AMBIENT = "ambient"
    CHILLED = "chilled"
    FRAGILE = "fragile"


class DeliveryBatchStatus(StrEnum):
    """Operational lifecycle of a shared-delivery batch/route."""

    PLANNED = "planned"
    ASSIGNED = "assigned"
    DISPATCHED = "dispatched"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DeliveryAssignmentStatus(StrEnum):
    """Truthful per-order delivery tracking states."""

    REQUESTED = "requested"
    ELIGIBLE = "eligible"
    ASSIGNED = "assigned"
    DISPATCHED = "dispatched"
    DELIVERED = "delivered"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"
    CANCELLED = "cancelled"


_VALID_HANDLING_SQL = ", ".join(f"'{h.value}'" for h in HandlingRequirement)
_VALID_BATCH_STATUS_SQL = ", ".join(f"'{s.value}'" for s in DeliveryBatchStatus)
_VALID_ASSIGNMENT_STATUS_SQL = ", ".join(f"'{s.value}'" for s in DeliveryAssignmentStatus)


class ServiceArea(Base):
    """Geographic area eligible for shared-delivery batch operations."""

    __tablename__ = "service_areas"
    __table_args__ = (Index("ix_service_areas_state_district", "state", "district"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    postal_prefixes: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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


class DeliveryBatch(Base):
    """Scheduled shared-delivery batch with explicit capacity, window, and handling bounds."""

    __tablename__ = "delivery_batches"
    __table_args__ = (
        CheckConstraint("window_end_at > window_start_at", name="valid_delivery_window"),
        CheckConstraint("max_weight_kg > 0", name="positive_max_weight_kg"),
        CheckConstraint("reserved_weight_kg >= 0", name="non_negative_reserved_weight_kg"),
        CheckConstraint("reserved_weight_kg <= max_weight_kg", name="weight_within_capacity"),
        CheckConstraint("max_orders > 0", name="positive_max_orders"),
        CheckConstraint("assigned_orders_count >= 0", name="non_negative_assigned_orders"),
        CheckConstraint("assigned_orders_count <= max_orders", name="orders_within_capacity"),
        CheckConstraint(f"handling_mode IN ({_VALID_HANDLING_SQL})", name="valid_handling_mode"),
        CheckConstraint(f"status IN ({_VALID_BATCH_STATUS_SQL})", name="valid_status"),
        Index("ix_delivery_batches_area_window", "service_area_id", "window_start_at"),
        Index("ix_delivery_batches_status_window", "status", "window_start_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    service_area_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("service_areas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    batch_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    route_label: Mapped[str] = mapped_column(String(160), nullable=False)
    window_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    max_weight_kg: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    reserved_weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(10, 3),
        nullable=False,
        default=Decimal("0.000"),
    )
    max_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    assigned_orders_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    handling_mode: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=HandlingRequirement.AMBIENT.value,
    )
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=DeliveryBatchStatus.PLANNED.value,
        index=True,
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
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


class DeliveryAssignment(Base):
    """Per-order delivery lock and transparent eligibility/tracking record."""

    __tablename__ = "delivery_assignments"
    __table_args__ = (
        CheckConstraint("estimated_weight_kg > 0", name="positive_estimated_weight_kg"),
        CheckConstraint(
            f"handling_requirement IN ({_VALID_HANDLING_SQL})",
            name="valid_handling_requirement",
        ),
        CheckConstraint(f"status IN ({_VALID_ASSIGNMENT_STATUS_SQL})", name="valid_status"),
        CheckConstraint(
            "(requested_window_start_at IS NULL AND requested_window_end_at IS NULL) OR "
            "(requested_window_start_at IS NOT NULL AND requested_window_end_at IS NOT NULL "
            "AND requested_window_end_at > requested_window_start_at)",
            name="valid_requested_window",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    batch_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("delivery_batches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=DeliveryAssignmentStatus.REQUESTED.value,
        index=True,
    )
    estimated_weight_kg: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    handling_requirement: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=HandlingRequirement.AMBIENT.value,
    )
    requested_window_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    requested_window_end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    eligibility_reasons: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
    )
    assigned_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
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
