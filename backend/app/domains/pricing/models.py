"""Price source and market price observation models.

Domain invariants:
- Prices are stored as strictly positive integer minor units (`price_minor > 0`) plus
  an ISO-4217 3-letter currency code (`INR`) and an explicit `ProduceUnit`. Never use
  binary floating point for money.
- Every observation must carry explicit provenance: `source_id`, `verification_status`,
  `market_name`, `district`, `state`, `observed_at` (UTC), and `stale_after_hours > 0`.
- Estimated observations (`verification_status == 'estimated'`) MUST record
  `estimate_method`, `estimate_version`, `confidence_score` (0.000..1.000), and
  `input_summary`. Estimates are append-only rows and never overwrite verified observations.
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
from app.domains.products.models import ProduceUnit

DEFAULT_STALE_AFTER_HOURS = 48


class PriceSourceKind(StrEnum):
    """Origin classification for a price source."""

    VERIFIED_OBSERVED = "verified_observed"
    MANUAL = "manual"
    ESTIMATED = "estimated"
    DEMO = "demo"


class PriceVerificationStatus(StrEnum):
    """Truthfulness status attached to each stored price observation."""

    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    ESTIMATED = "estimated"
    DEMO = "demo"


class PriceFreshnessStatus(StrEnum):
    """Computed freshness state of a price observation at query time."""

    FRESH = "fresh"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


_VALID_SOURCE_KINDS_SQL = ", ".join(f"'{k.value}'" for k in PriceSourceKind)
_VALID_VERIFICATION_SQL = ", ".join(f"'{s.value}'" for s in PriceVerificationStatus)
_VALID_UNITS_SQL = ", ".join(f"'{u.value}'" for u in ProduceUnit)


class PriceSource(Base):
    """Registry of approved, manual, estimated, or demo market price sources."""

    __tablename__ = "price_sources"
    __table_args__ = (
        CheckConstraint(
            f"source_kind IN ({_VALID_SOURCE_KINDS_SQL})",
            name="valid_source_kind",
        ),
        CheckConstraint(
            "default_stale_after_hours > 0",
            name="positive_default_stale_after_hours",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    attribution_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    default_stale_after_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=DEFAULT_STALE_AFTER_HOURS,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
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


class PriceObservation(Base):
    """Append-only price observation or estimate with explicit provenance and freshness window."""

    __tablename__ = "price_observations"
    __table_args__ = (
        CheckConstraint("price_minor > 0", name="positive_price_minor"),
        CheckConstraint("length(currency) = 3", name="valid_currency_code"),
        CheckConstraint(f"unit IN ({_VALID_UNITS_SQL})", name="valid_unit"),
        CheckConstraint(
            f"verification_status IN ({_VALID_VERIFICATION_SQL})",
            name="valid_verification_status",
        ),
        CheckConstraint("stale_after_hours > 0", name="positive_stale_after_hours"),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="valid_confidence_score",
        ),
        CheckConstraint(
            "(verification_status != 'estimated') OR "
            "(estimate_method IS NOT NULL AND estimate_version IS NOT NULL "
            "AND confidence_score IS NOT NULL AND input_summary IS NOT NULL)",
            name="estimate_requires_provenance",
        ),
        Index("ix_price_observations_product_observed", "product_id", "observed_at"),
        Index(
            "ix_price_observations_product_status_observed",
            "product_id",
            "verification_status",
            "observed_at",
        ),
        Index(
            "ix_price_observations_location_observed",
            "state",
            "district",
            "observed_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    product_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("price_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    price_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    market_name: Mapped[str] = mapped_column(String(160), nullable=False)
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    stale_after_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=DEFAULT_STALE_AFTER_HOURS,
    )
    estimate_method: Mapped[str | None] = mapped_column(String(120), nullable=True)
    estimate_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    input_summary: Mapped[dict[str, object] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
