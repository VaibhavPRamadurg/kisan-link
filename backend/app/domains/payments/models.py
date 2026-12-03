"""Simulated payment intent and attempt models.

Domain invariants:
- ALL payments in Phase 5 are strictly simulated (`is_simulated = true` enforced at DB level).
- No real funds move, and NO sensitive payment instrument data (card numbers, CVV,
  UPI IDs, bank account numbers, or gateway tokens) is ever accepted or stored.
- Completed simulated payments cannot silently revert to pending or failed.
"""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

SIMULATED_PAYMENT_DISCLAIMER = (
    "SIMULATED PAYMENT ONLY — No real money is charged or transferred. "
    "Do not enter real card, UPI, or bank details."
)


class SimulatedPaymentStatus(StrEnum):
    """Reconciliation-safe simulated payment statuses."""

    SIMULATED_PENDING = "simulated_pending"
    SIMULATED_SUCCEEDED = "simulated_succeeded"
    SIMULATED_FAILED = "simulated_failed"
    SIMULATED_CANCELLED = "simulated_cancelled"
    SIMULATED_REFUNDED = "simulated_refunded"


_VALID_PAYMENT_STATUSES_SQL = ", ".join(f"'{s.value}'" for s in SimulatedPaymentStatus)
_VALID_ATTEMPT_OUTCOMES_SQL = (
    "'simulated_succeeded', 'simulated_failed', 'simulated_cancelled', 'simulated_refunded'"
)


class SimulatedPaymentIntent(Base):
    """Simulated payment intent linked 1:1 with a consumer order."""

    __tablename__ = "simulated_payment_intents"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="positive_amount_minor"),
        CheckConstraint("length(currency) = 3", name="valid_currency_code"),
        CheckConstraint(f"status IN ({_VALID_PAYMENT_STATUSES_SQL})", name="valid_status"),
        CheckConstraint("is_simulated = true", name="must_be_simulated"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("orders.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    consumer_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=SimulatedPaymentStatus.SIMULATED_PENDING.value,
        index=True,
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    receipt_code: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    disclaimer_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default=SIMULATED_PAYMENT_DISCLAIMER,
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


class SimulatedPaymentAttempt(Base):
    """Immutable log of each simulated payment confirmation/cancellation/refund event."""

    __tablename__ = "simulated_payment_attempts"
    __table_args__ = (
        CheckConstraint(f"outcome IN ({_VALID_ATTEMPT_OUTCOMES_SQL})", name="valid_outcome"),
        CheckConstraint("is_simulated = true", name="must_be_simulated"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    intent_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("simulated_payment_intents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[UUID | None] = mapped_column(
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
