"""Freshness calculation helpers for market price observations."""

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.domains.pricing.models import DEFAULT_STALE_AFTER_HOURS, PriceFreshnessStatus


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def compute_freshness(
    observed_at: datetime | None,
    stale_after_hours: int = DEFAULT_STALE_AFTER_HOURS,
    now: datetime | None = None,
) -> PriceFreshnessStatus:
    """Classify an observation as `fresh`, `stale`, or `unavailable`.

    - Missing `observed_at` -> `unavailable` (never fabricated as fresh).
    - Age strictly greater than `stale_after_hours` -> `stale`.
    - Otherwise -> `fresh`.
    """
    if stale_after_hours <= 0:
        raise ValueError("stale_after_hours must be strictly positive")
    if observed_at is None:
        return PriceFreshnessStatus.UNAVAILABLE

    observed_utc = _ensure_utc(observed_at)
    reference_utc = _ensure_utc(now) if now is not None else datetime.now(UTC)
    if reference_utc - observed_utc > timedelta(hours=stale_after_hours):
        return PriceFreshnessStatus.STALE
    return PriceFreshnessStatus.FRESH


def compute_age_hours(
    observed_at: datetime,
    now: datetime | None = None,
) -> Decimal:
    """Return non-negative age of an observation in hours, rounded to 2 decimal places."""
    observed_utc = _ensure_utc(observed_at)
    reference_utc = _ensure_utc(now) if now is not None else datetime.now(UTC)
    delta_seconds = max(0.0, (reference_utc - observed_utc).total_seconds())
    hours = Decimal(str(delta_seconds)) / Decimal("3600")
    return hours.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
