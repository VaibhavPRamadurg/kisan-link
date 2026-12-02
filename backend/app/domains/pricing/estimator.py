"""Explicit estimate provider interface for Price Intelligence.

Domain invariants:
- Any estimator must expose its `method` and `version`, and return a structured
  `PriceEstimateResult` containing `price_minor`, `unit`, `confidence_score`, and
  `input_summary`.
- Recording an estimate ALWAYS appends a `verification_status='estimated'` row and
  never modifies or overwrites any verified observation.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy.orm import Session

from app.domains.auth.models import User
from app.domains.pricing.models import PriceObservation, PriceVerificationStatus
from app.domains.pricing.schemas import (
    PriceObservationCreateRequest,
    PriceObservationResponse,
)
from app.domains.pricing.service import create_price_observation
from app.domains.products.models import ProduceUnit


@dataclass(frozen=True)
class PriceEstimateResult:
    """Structured output from a price estimator with mandatory provenance."""

    price_minor: int
    currency: str
    unit: ProduceUnit
    estimate_method: str
    estimate_version: str
    confidence_score: Decimal
    input_summary: dict[str, Any]
    observed_at: datetime
    notes: str | None = None


class PriceEstimator(Protocol):
    """Protocol for pluggable price estimators that never overwrite verified data."""

    method: str
    version: str

    def estimate(
        self,
        *,
        product_id: UUID,
        observations: list[PriceObservation],
    ) -> PriceEstimateResult | None:
        """Compute an estimate from historical observations, or None if insufficient data."""
        ...


def record_price_estimate(
    db: Session,
    *,
    actor: User,
    product_id: UUID,
    source_id: UUID,
    market_name: str,
    district: str,
    state: str,
    estimate: PriceEstimateResult,
    stale_after_hours: int | None = None,
) -> PriceObservationResponse:
    """Persist an estimator output as an append-only `estimated` observation."""
    payload = PriceObservationCreateRequest(
        product_id=product_id,
        source_id=source_id,
        verification_status=PriceVerificationStatus.ESTIMATED,
        price_minor=estimate.price_minor,
        currency=estimate.currency,
        unit=estimate.unit,
        market_name=market_name,
        district=district,
        state=state,
        observed_at=estimate.observed_at.astimezone(UTC)
        if estimate.observed_at.tzinfo is not None
        else estimate.observed_at.replace(tzinfo=UTC),
        stale_after_hours=stale_after_hours,
        estimate_method=estimate.estimate_method,
        estimate_version=estimate.estimate_version,
        confidence_score=estimate.confidence_score,
        input_summary=estimate.input_summary,
        notes=estimate.notes,
    )
    return create_price_observation(db, actor=actor, payload=payload)
