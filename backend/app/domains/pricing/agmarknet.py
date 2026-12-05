"""Official Government of India Agmarknet (data.gov.in) daily mandi price sync.

Domain invariants:
- Fetches verified wholesale daily mandi prices from data.gov.in (Ministry of Agriculture
  and Farmers Welfare — resource `9ef84268-d588-465a-a308-a864a43d0070`).
- Converts INR/quintal prices using exact `Decimal` arithmetic into integer paise
  (`price_minor`), never binary floating point.
- Deduplicates idempotently so repeated syncs never inflate observation history.
- Never logs `DATA_GOV_IN_API_KEY`.
"""

import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.config import get_settings
from app.core.errors import AppError
from app.domains.auth.models import User
from app.domains.pricing.models import (
    PriceObservation,
    PriceSource,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.pricing.schemas import AgmarknetSyncRequest, AgmarknetSyncResponse
from app.domains.products.models import ProduceUnit, Product

logger = logging.getLogger("kisan_link.pricing.agmarknet")

AGMARKNET_SOURCE_SLUG = "agmarknet-data-gov-in"
AGMARKNET_SOURCE_NAME = "Agmarknet (Ministry of Agriculture / data.gov.in)"
AGMARKNET_ATTRIBUTION_URL = (
    "https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi"
)
AGMARKNET_API_BASE = "https://api.data.gov.in/resource"

# Maps normalized Agmarknet commodity keywords to Kisan Link catalog product slugs.
_COMMODITY_SLUG_ALIASES: dict[str, str] = {
    "tomato": "tomato",
    "onion": "onion-red",
    "onion green": "onion-red",
    "potato": "potato",
    "spinach": "spinach",
    "palak": "spinach",
    "coriander": "coriander",
    "coriander leaves": "coriander",
    "coriander(leaves)": "coriander",
    "green chilli": "green-chilli",
    "green chillies": "green-chilli",
    "chilli": "green-chilli",
    "banana": "banana-yelakki",
    "banana green": "banana-yelakki",
    "mango": "mango-alphonso",
    "rice": "rice-sona-masoori",
    "paddy": "rice-sona-masoori",
    "arhar": "tur-dal",
    "arhar dal": "tur-dal",
    "tur": "tur-dal",
    "toor": "tur-dal",
    "red gram": "tur-dal",
}


@dataclass(frozen=True)
class AgmarknetRecord:
    """Normalized single row returned by the data.gov.in Agmarknet API."""

    state: str
    district: str
    market: str
    commodity: str
    variety: str | None
    grade: str | None
    arrival_date: str
    min_price_qtl: Decimal | None
    max_price_qtl: Decimal | None
    modal_price_qtl: Decimal | None


class AgmarknetFetcher(Protocol):
    """Protocol for fetching daily mandi records (swappable in tests)."""

    def fetch_records(
        self,
        *,
        state: str | None = None,
        district: str | None = None,
        commodity: str | None = None,
        limit: int = 100,
    ) -> list[AgmarknetRecord]: ...


def _parse_decimal(raw: Any) -> Decimal | None:
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "")
    if not text:
        return None
    try:
        val = Decimal(text)
    except InvalidOperation:
        return None
    return val if val > 0 else None


def _parse_raw_record(row: dict[str, Any]) -> AgmarknetRecord | None:
    state = str(row.get("state") or "").strip()
    district = str(row.get("district") or "").strip()
    market = str(row.get("market") or "").strip()
    commodity = str(row.get("commodity") or "").strip()
    arrival_date = str(row.get("arrival_date") or "").strip()
    if not (state and district and market and commodity and arrival_date):
        return None

    variety = str(row.get("variety") or "").strip() or None
    grade = str(row.get("grade") or "").strip() or None
    return AgmarknetRecord(
        state=state,
        district=district,
        market=market,
        commodity=commodity,
        variety=variety,
        grade=grade,
        arrival_date=arrival_date,
        min_price_qtl=_parse_decimal(row.get("min_price")),
        max_price_qtl=_parse_decimal(row.get("max_price")),
        modal_price_qtl=_parse_decimal(row.get("modal_price")),
    )


class HttpAgmarknetClient:
    """Live HTTP client for the official data.gov.in Agmarknet daily prices API."""

    def __init__(self, *, api_key: str, resource_id: str, timeout_seconds: float = 45.0) -> None:
        self._api_key = api_key
        self._resource_id = resource_id
        self._timeout = timeout_seconds

    def fetch_records(
        self,
        *,
        state: str | None = None,
        district: str | None = None,
        commodity: str | None = None,
        limit: int = 100,
    ) -> list[AgmarknetRecord]:
        params: dict[str, str | int] = {
            "api-key": self._api_key,
            "format": "json",
            "limit": limit,
        }
        if state:
            params["filters[state]"] = state
        if district:
            params["filters[district]"] = district
        if commodity:
            params["filters[commodity]"] = commodity

        url = f"{AGMARKNET_API_BASE}/{self._resource_id}"
        headers = {
            "Accept": "application/json",
            "User-Agent": "KisanLink/1.0",
        }
        response: httpx.Response | None = None
        last_exc: Exception | None = None
        for _attempt in range(2):
            try:
                with httpx.Client(timeout=self._timeout, headers=headers) as client:
                    response = client.get(url, params=params)
                break
            except httpx.HTTPError as exc:
                last_exc = exc
                logger.warning("Agmarknet HTTP request attempt failed: %s", type(exc).__name__)
        if response is None:
            raise AppError(
                status_code=502,
                code="UPSTREAM_UNAVAILABLE",
                message=(
                    "data.gov.in Agmarknet API timed out or could not be reached. "
                    "Try filtering by State or Commodity, or retry shortly."
                ),
            ) from last_exc

        if response.status_code in (401, 403):
            raise AppError(
                status_code=502,
                code="UPSTREAM_AUTH_ERROR",
                message="data.gov.in rejected DATA_GOV_IN_API_KEY. Verify your API key.",
            )
        if response.status_code >= 400:
            raise AppError(
                status_code=502,
                code="UPSTREAM_ERROR",
                message=f"data.gov.in Agmarknet API returned HTTP {response.status_code}.",
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise AppError(
                status_code=502,
                code="UPSTREAM_INVALID_RESPONSE",
                message="data.gov.in Agmarknet API returned non-JSON data.",
            ) from exc

        raw_records = payload.get("records")
        if not isinstance(raw_records, list):
            return []

        parsed: list[AgmarknetRecord] = []
        for item in raw_records:
            if isinstance(item, dict):
                rec = _parse_raw_record(item)
                if rec is not None:
                    parsed.append(rec)
        return parsed


def _normalize_commodity_key(text: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", " ", text.lower())
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned).strip()
    return cleaned


def match_commodity_to_product(commodity: str, products: list[Product]) -> Product | None:
    """Match an Agmarknet commodity string to an active Kisan Link catalog product."""
    by_slug = {p.slug.lower(): p for p in products}
    by_name = {_normalize_commodity_key(p.name): p for p in products}

    raw_lower = commodity.strip().lower()
    norm = _normalize_commodity_key(commodity)

    # 1. Exact product name match
    if norm in by_name:
        return by_name[norm]

    # 2. Direct alias table lookup
    for candidate in (raw_lower, norm):
        slug = _COMMODITY_SLUG_ALIASES.get(candidate)
        if slug and slug in by_slug:
            return by_slug[slug]

    # 3. Prefix/token match against alias keys (e.g. "Arhar (Tur/Red Gram)(Whole)" -> "arhar")
    tokens = norm.split()
    if tokens:
        first_two = " ".join(tokens[:2])
        for key in (first_two, tokens[0]):
            slug = _COMMODITY_SLUG_ALIASES.get(key)
            if slug and slug in by_slug:
                return by_slug[slug]
            if key in by_name:
                return by_name[key]

    return None


def parse_arrival_date_utc(raw: str) -> datetime | None:
    """Parse Agmarknet `DD/MM/YYYY` (or ISO `YYYY-MM-DD`) into midday IST (`06:30 UTC`)."""
    text = raw.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(hour=6, minute=30, second=0, microsecond=0, tzinfo=UTC)
        except ValueError:
            continue
    return None


def quintal_inr_to_paise(price_inr_qtl: Decimal) -> int:
    """Convert INR per quintal into exact integer paise per quintal."""
    return int((price_inr_qtl * Decimal("100")).to_integral_value())


def get_or_create_agmarknet_source(db: Session, *, actor_id: Any | None = None) -> PriceSource:
    """Return the official Agmarknet PriceSource, creating it once if absent."""
    source = db.scalar(select(PriceSource).where(PriceSource.slug == AGMARKNET_SOURCE_SLUG))
    if source is not None:
        return source

    source = PriceSource(
        slug=AGMARKNET_SOURCE_SLUG,
        name=AGMARKNET_SOURCE_NAME,
        source_kind=PriceSourceKind.VERIFIED_OBSERVED.value,
        description=(
            "Official daily wholesale market (mandi) commodity prices published by the "
            "Directorate of Marketing & Inspection, Ministry of Agriculture & Farmers Welfare, "
            "Government of India via data.gov.in."
        ),
        attribution_url=AGMARKNET_ATTRIBUTION_URL,
        default_stale_after_hours=48,
        is_active=True,
        created_by_user_id=actor_id,
    )
    db.add(source)
    db.flush()
    return source


def get_default_agmarknet_fetcher() -> AgmarknetFetcher:
    """Build the live data.gov.in client from environment settings."""
    settings = get_settings()
    api_key = (settings.data_gov_in_api_key or "").strip()
    if not api_key:
        raise AppError(
            status_code=503,
            code="AGMARKNET_NOT_CONFIGURED",
            message=(
                "DATA_GOV_IN_API_KEY is not configured. Register a free API key at "
                "https://data.gov.in and set DATA_GOV_IN_API_KEY in .env."
            ),
        )
    return HttpAgmarknetClient(
        api_key=api_key,
        resource_id=settings.agmarknet_resource_id,
    )


def sync_agmarknet_observations(
    db: Session,
    *,
    actor: User | None,
    payload: AgmarknetSyncRequest,
    fetcher: AgmarknetFetcher | None = None,
) -> AgmarknetSyncResponse:
    """Fetch daily Agmarknet mandi rows and idempotently ingest verified observations."""
    client = fetcher or get_default_agmarknet_fetcher()
    records = client.fetch_records(
        state=payload.state,
        district=payload.district,
        commodity=payload.commodity,
        limit=payload.limit,
    )

    source = get_or_create_agmarknet_source(db, actor_id=actor.id if actor else None)
    products = list(db.scalars(select(Product).where(Product.is_active.is_(True))).all())

    matched_records = 0
    inserted = 0
    skipped_duplicates = 0
    skipped_invalid = 0
    unmatched_set: set[str] = set()
    seen_in_batch: set[tuple[Any, ...]] = set()

    for rec in records:
        product = match_commodity_to_product(rec.commodity, products)
        if product is None:
            unmatched_set.add(rec.commodity)
            continue

        matched_records += 1
        observed_at = parse_arrival_date_utc(rec.arrival_date)
        if observed_at is None or rec.modal_price_qtl is None:
            skipped_invalid += 1
            continue

        price_minor = quintal_inr_to_paise(rec.modal_price_qtl)
        if price_minor <= 0:
            skipped_invalid += 1
            continue

        dedup_key = (
            source.id,
            product.id,
            rec.market[:160],
            rec.district[:120],
            rec.state[:120],
            observed_at,
            price_minor,
        )
        if dedup_key in seen_in_batch:
            skipped_duplicates += 1
            continue
        seen_in_batch.add(dedup_key)

        existing = db.scalar(
            select(PriceObservation.id).where(
                PriceObservation.source_id == source.id,
                PriceObservation.product_id == product.id,
                PriceObservation.market_name == rec.market[:160],
                PriceObservation.district == rec.district[:120],
                PriceObservation.state == rec.state[:120],
                PriceObservation.observed_at == observed_at,
                PriceObservation.price_minor == price_minor,
            )
        )
        if existing is not None:
            skipped_duplicates += 1
            continue

        note_parts = []
        if rec.variety:
            note_parts.append(f"Variety: {rec.variety}")
        if rec.grade:
            note_parts.append(f"Grade: {rec.grade}")
        if rec.min_price_qtl is not None and rec.max_price_qtl is not None:
            note_parts.append(
                f"Range: ₹{rec.min_price_qtl:.0f}–₹{rec.max_price_qtl:.0f}/qtl "
                f"(Modal ₹{rec.modal_price_qtl:.0f}/qtl)"
            )
        note_parts.append("Synced from Agmarknet (data.gov.in)")

        obs = PriceObservation(
            product_id=product.id,
            source_id=source.id,
            verification_status=PriceVerificationStatus.VERIFIED.value,
            price_minor=price_minor,
            currency="INR",
            unit=ProduceUnit.QUINTAL.value,
            market_name=rec.market[:160],
            district=rec.district[:120],
            state=rec.state[:120],
            observed_at=observed_at,
            stale_after_hours=source.default_stale_after_hours,
            input_summary={
                "commodity": rec.commodity,
                "variety": rec.variety,
                "grade": rec.grade,
                "arrival_date": rec.arrival_date,
                "min_price_inr_qtl": str(rec.min_price_qtl) if rec.min_price_qtl else None,
                "modal_price_inr_qtl": str(rec.modal_price_qtl),
                "max_price_inr_qtl": str(rec.max_price_qtl) if rec.max_price_qtl else None,
            },
            notes=" · ".join(note_parts),
            recorded_by_user_id=actor.id if actor else None,
        )
        db.add(obs)
        inserted += 1

    if actor is not None:
        record_audit_event(
            db,
            actor_id=actor.id,
            action="pricing.agmarknet.synced",
            target_type="price_source",
            target_id=source.id,
            payload={
                "state": payload.state,
                "district": payload.district,
                "commodity": payload.commodity,
                "fetched_records": len(records),
                "matched_records": matched_records,
                "inserted_observations": inserted,
                "skipped_duplicates": skipped_duplicates,
            },
        )

    db.commit()
    return AgmarknetSyncResponse(
        source_id=source.id,
        source_name=source.name,
        fetched_records=len(records),
        matched_records=matched_records,
        inserted_observations=inserted,
        skipped_duplicates=skipped_duplicates,
        skipped_invalid=skipped_invalid,
        unmatched_commodities=sorted(unmatched_set)[:20],
        synced_at=datetime.now(UTC),
    )
