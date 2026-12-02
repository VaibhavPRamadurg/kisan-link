"""Produce taxonomy, farmer listings, and inventory models.

Domain invariants:
- Prices are stored as strictly positive integer minor units (e.g. paise for INR) plus
  an ISO-4217 currency code. Never use binary floating point for money.
- Inventory quantities (`available_quantity`, `reserved_quantity`) can never go below zero.
- `location_label` stores coarse city/district/state text only — never exact farm coordinates.
- Consumer visibility requires `moderation_status == 'approved'`,
  `availability_status == 'available'`, and `available_quantity > 0`.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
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


class ProduceUnit(StrEnum):
    """Supported produce units for listings and inventory."""

    KG = "kg"
    G = "g"
    QUINTAL = "quintal"
    BUNCH = "bunch"
    PIECE = "piece"
    CRATE = "crate"


class ListingAvailabilityStatus(StrEnum):
    """Farmer-controlled availability lifecycle for a listing."""

    DRAFT = "draft"
    AVAILABLE = "available"
    PAUSED = "paused"
    SOLD_OUT = "sold_out"
    ARCHIVED = "archived"


class ListingModerationStatus(StrEnum):
    """Admin moderation state gating consumer visibility."""

    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    PAUSED_BY_ADMIN = "paused_by_admin"


_VALID_UNITS_SQL = ", ".join(f"'{u.value}'" for u in ProduceUnit)
_VALID_AVAILABILITY_SQL = ", ".join(f"'{s.value}'" for s in ListingAvailabilityStatus)
_VALID_MODERATION_SQL = ", ".join(f"'{s.value}'" for s in ListingModerationStatus)


class Product(Base):
    """Canonical produce taxonomy entry (not a seller's stock)."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(
            f"default_unit IN ({_VALID_UNITS_SQL})",
            name="valid_default_unit",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    default_unit: Mapped[str] = mapped_column(String(24), nullable=False)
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


class Listing(Base):
    """A farmer's produce offer with explicit unit, minor-unit price, and moderation status."""

    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint("price_minor > 0", name="positive_price_minor"),
        CheckConstraint("length(currency) = 3", name="valid_currency_code"),
        CheckConstraint(f"unit IN ({_VALID_UNITS_SQL})", name="valid_unit"),
        CheckConstraint(
            f"availability_status IN ({_VALID_AVAILABILITY_SQL})",
            name="valid_availability_status",
        ),
        CheckConstraint(
            f"moderation_status IN ({_VALID_MODERATION_SQL})",
            name="valid_moderation_status",
        ),
        Index("ix_listings_farmer_created", "farmer_id", "created_at"),
        Index(
            "ix_listings_public_catalog",
            "moderation_status",
            "availability_status",
            "created_at",
        ),
        Index("ix_listings_product_price", "product_id", "price_minor"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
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
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    quality_grade: Mapped[str | None] = mapped_column(String(48), nullable=True)
    harvest_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    availability_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ListingAvailabilityStatus.AVAILABLE.value,
        index=True,
    )
    moderation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ListingModerationStatus.PENDING_REVIEW.value,
        index=True,
    )
    moderation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    location_label: Mapped[str] = mapped_column(String(160), nullable=False)
    media_keys: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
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


class ListingInventory(Base):
    """On-hand and reserved produce stock for a listing. Quantities cannot go below zero."""

    __tablename__ = "listing_inventory"
    __table_args__ = (
        CheckConstraint("available_quantity >= 0", name="non_negative_available_quantity"),
        CheckConstraint("reserved_quantity >= 0", name="non_negative_reserved_quantity"),
        CheckConstraint(f"unit IN ({_VALID_UNITS_SQL})", name="valid_unit"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    listing_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("listings.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    available_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    reserved_quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        nullable=False,
        default=Decimal("0.000"),
    )
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
