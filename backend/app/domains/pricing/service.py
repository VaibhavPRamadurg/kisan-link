"""Service layer for Price Intelligence sources and append-only observations.

Domain invariants enforced here:
- Only admins may create price sources or ingest observations via admin endpoints.
- A `demo` or `estimated` price source can never record a `verified` observation.
- Observations are strictly append-only: ingesting an estimate or demo row never
  mutates or overwrites an existing verified observation.
- Every admin source creation and observation ingestion records an `AuditEvent`.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.core.pagination import decode_timestamp_cursor, encode_timestamp_cursor
from app.domains.auth.models import User
from app.domains.pricing.freshness import compute_age_hours, compute_freshness
from app.domains.pricing.models import (
    PriceFreshnessStatus,
    PriceObservation,
    PriceSource,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.pricing.schemas import (
    PriceObservationCreateRequest,
    PriceObservationListResponse,
    PriceObservationResponse,
    PriceSourceCreateRequest,
    ProductPriceSummaryResponse,
)
from app.domains.pricing.units import UnitConversionError, normalize_price_minor
from app.domains.products.models import ProduceUnit, Product


def serialize_observation(
    observation: PriceObservation,
    *,
    product: Product,
    source: PriceSource,
    display_unit: ProduceUnit | None = None,
    now: datetime | None = None,
) -> PriceObservationResponse:
    """Build a provenance-complete API response with computed freshness and optional unit view."""
    ref_now = now or datetime.now(UTC)
    obs_unit = ProduceUnit(observation.unit)
    display_price_minor: int | None = None
    resolved_display_unit: ProduceUnit | None = None
    if display_unit is not None:
        try:
            display_price_minor = normalize_price_minor(
                observation.price_minor,
                obs_unit,
                display_unit,
            )
            resolved_display_unit = display_unit
        except UnitConversionError:
            display_price_minor = None
            resolved_display_unit = None

    return PriceObservationResponse(
        id=observation.id,
        product_id=observation.product_id,
        product_slug=product.slug,
        product_name=product.name,
        source_id=observation.source_id,
        source_slug=source.slug,
        source_name=source.name,
        source_kind=PriceSourceKind(source.source_kind),
        verification_status=PriceVerificationStatus(observation.verification_status),
        freshness_status=compute_freshness(
            observation.observed_at,
            stale_after_hours=observation.stale_after_hours,
            now=ref_now,
        ),
        age_hours=compute_age_hours(observation.observed_at, now=ref_now),
        price_minor=observation.price_minor,
        currency=observation.currency,
        unit=obs_unit,
        display_price_minor=display_price_minor,
        display_unit=resolved_display_unit,
        market_name=observation.market_name,
        district=observation.district,
        state=observation.state,
        observed_at=observation.observed_at,
        stale_after_hours=observation.stale_after_hours,
        estimate_method=observation.estimate_method,
        estimate_version=observation.estimate_version,
        confidence_score=observation.confidence_score,
        input_summary=observation.input_summary,
        notes=observation.notes,
        created_at=observation.created_at,
    )


def create_price_source(
    db: Session,
    *,
    actor: User,
    payload: PriceSourceCreateRequest,
) -> PriceSource:
    """Create a price source and record an immutable audit event."""
    existing = db.scalar(select(PriceSource).where(PriceSource.slug == payload.slug))
    if existing is not None:
        raise AppError(
            status_code=409,
            code="CONFLICT",
            message=f"A price source with slug '{payload.slug}' already exists.",
        )

    source = PriceSource(
        slug=payload.slug,
        name=payload.name,
        source_kind=payload.source_kind.value,
        description=payload.description,
        attribution_url=payload.attribution_url,
        default_stale_after_hours=payload.default_stale_after_hours,
        is_active=True,
        created_by_user_id=actor.id,
    )
    db.add(source)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        action="price_source.created",
        target_type="price_source",
        target_id=source.id,
        payload={
            "slug": source.slug,
            "name": source.name,
            "source_kind": source.source_kind,
            "default_stale_after_hours": source.default_stale_after_hours,
        },
    )
    db.commit()
    db.refresh(source)
    return source


def list_price_sources(
    db: Session,
    *,
    active_only: bool = False,
) -> list[PriceSource]:
    """Return price sources ordered alphabetically by name."""
    stmt = select(PriceSource).order_by(PriceSource.name.asc(), PriceSource.slug.asc())
    if active_only:
        stmt = stmt.where(PriceSource.is_active.is_(True))
    return list(db.scalars(stmt).all())


def _validate_source_and_status_compatibility(
    source: PriceSource,
    verification_status: PriceVerificationStatus,
) -> None:
    """Prevent demo or estimated sources from claiming verified market observations."""
    source_kind = PriceSourceKind(source.source_kind)
    if source_kind == PriceSourceKind.DEMO and verification_status != PriceVerificationStatus.DEMO:
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message="A demo price source may only record observations with status 'demo'.",
        )
    if (
        source_kind == PriceSourceKind.ESTIMATED
        and verification_status != PriceVerificationStatus.ESTIMATED
    ):
        raise AppError(
            status_code=422,
            code="VALIDATION_ERROR",
            message=(
                "An estimated price source may only record observations with status 'estimated'."
            ),
        )


def create_price_observation(
    db: Session,
    *,
    actor: User,
    payload: PriceObservationCreateRequest,
) -> PriceObservationResponse:
    """Append a provenance-backed price observation and record an audit event."""
    product = db.get(Product, payload.product_id)
    if product is None or not product.is_active:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Active produce item not found for product_id.",
        )

    source = db.get(PriceSource, payload.source_id)
    if source is None or not source.is_active:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Active price source not found for source_id.",
        )

    _validate_source_and_status_compatibility(source, payload.verification_status)

    stale_after = (
        payload.stale_after_hours
        if payload.stale_after_hours is not None
        else source.default_stale_after_hours
    )

    observation = PriceObservation(
        product_id=product.id,
        source_id=source.id,
        verification_status=payload.verification_status.value,
        price_minor=payload.price_minor,
        currency=payload.currency,
        unit=payload.unit.value,
        market_name=payload.market_name,
        district=payload.district,
        state=payload.state,
        observed_at=payload.observed_at,
        stale_after_hours=stale_after,
        estimate_method=payload.estimate_method,
        estimate_version=payload.estimate_version,
        confidence_score=payload.confidence_score,
        input_summary=payload.input_summary,
        notes=payload.notes,
        recorded_by_user_id=actor.id,
    )
    db.add(observation)
    db.flush()

    record_audit_event(
        db,
        actor_id=actor.id,
        action="price_observation.created",
        target_type="price_observation",
        target_id=observation.id,
        payload={
            "product_id": str(product.id),
            "product_slug": product.slug,
            "source_id": str(source.id),
            "source_slug": source.slug,
            "verification_status": observation.verification_status,
            "price_minor": observation.price_minor,
            "currency": observation.currency,
            "unit": observation.unit,
            "market_name": observation.market_name,
            "district": observation.district,
            "state": observation.state,
            "observed_at": observation.observed_at.isoformat(),
        },
    )
    db.commit()
    db.refresh(observation)
    return serialize_observation(observation, product=product, source=source)


def list_price_observations(
    db: Session,
    *,
    product_id: UUID | None = None,
    market_name: str | None = None,
    district: str | None = None,
    state: str | None = None,
    verification_status: PriceVerificationStatus | None = None,
    display_unit: ProduceUnit | None = None,
    limit: int = 20,
    cursor: str | None = None,
) -> PriceObservationListResponse:
    """Return cursor-paginated market price observations with full provenance."""
    stmt = (
        select(PriceObservation, Product, PriceSource)
        .join(Product, PriceObservation.product_id == Product.id)
        .join(PriceSource, PriceObservation.source_id == PriceSource.id)
    )

    if product_id is not None:
        stmt = stmt.where(PriceObservation.product_id == product_id)
    if market_name:
        stmt = stmt.where(PriceObservation.market_name.ilike(f"%{market_name.strip()}%"))
    if district:
        stmt = stmt.where(PriceObservation.district.ilike(f"%{district.strip()}%"))
    if state:
        stmt = stmt.where(PriceObservation.state.ilike(f"%{state.strip()}%"))
    if verification_status is not None:
        stmt = stmt.where(PriceObservation.verification_status == verification_status.value)

    if cursor is not None:
        cursor_observed_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                PriceObservation.observed_at < cursor_observed_at,
                and_(
                    PriceObservation.observed_at == cursor_observed_at,
                    PriceObservation.id < cursor_id,
                ),
            )
        )

    stmt = stmt.order_by(PriceObservation.observed_at.desc(), PriceObservation.id.desc()).limit(
        limit + 1
    )
    rows = list(db.execute(stmt).all())
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    now = datetime.now(UTC)
    items = [
        serialize_observation(obs, product=prod, source=src, display_unit=display_unit, now=now)
        for obs, prod, src in page_rows
    ]
    next_cursor = (
        encode_timestamp_cursor(
            created_at=page_rows[-1][0].observed_at,
            item_id=page_rows[-1][0].id,
        )
        if has_more and page_rows
        else None
    )
    return PriceObservationListResponse(items=items, next_cursor=next_cursor)


def get_product_price_summary(
    db: Session,
    *,
    product_id: UUID,
    district: str | None = None,
    state: str | None = None,
    display_unit: ProduceUnit | None = None,
) -> ProductPriceSummaryResponse:
    """Return latest verified, estimated, and unverified/demo prices for a product.

    Never fabricates a price when no observations exist and never merges an estimate
    or demo row into `latest_verified`.
    """
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise AppError(
            status_code=404,
            code="NOT_FOUND",
            message="Active produce item not found.",
        )

    base_filters = [PriceObservation.product_id == product.id]
    if district:
        base_filters.append(PriceObservation.district.ilike(f"%{district.strip()}%"))
    if state:
        base_filters.append(PriceObservation.state.ilike(f"%{state.strip()}%"))

    total_observations = (
        db.scalar(select(func.count(PriceObservation.id)).where(*base_filters)) or 0
    )

    def _latest_for_statuses(
        statuses: tuple[PriceVerificationStatus, ...],
    ) -> PriceObservationResponse | None:
        stmt = (
            select(PriceObservation, PriceSource)
            .join(PriceSource, PriceObservation.source_id == PriceSource.id)
            .where(
                *base_filters,
                PriceObservation.verification_status.in_([s.value for s in statuses]),
            )
            .order_by(PriceObservation.observed_at.desc(), PriceObservation.id.desc())
            .limit(1)
        )
        row = db.execute(stmt).first()
        if row is None:
            return None
        obs, src = row
        return serialize_observation(
            obs,
            product=product,
            source=src,
            display_unit=display_unit,
            now=now,
        )

    now = datetime.now(UTC)
    latest_verified = _latest_for_statuses((PriceVerificationStatus.VERIFIED,))
    latest_estimate = _latest_for_statuses((PriceVerificationStatus.ESTIMATED,))
    latest_unverified_or_demo = _latest_for_statuses(
        (PriceVerificationStatus.UNVERIFIED, PriceVerificationStatus.DEMO)
    )

    if total_observations == 0:
        overall_status = PriceFreshnessStatus.UNAVAILABLE
        availability_note = (
            "No market price observations are currently available for this produce item."
        )
    elif latest_verified is not None:
        overall_status = latest_verified.freshness_status
        if overall_status == PriceFreshnessStatus.STALE:
            availability_note = (
                "Latest verified market observation is stale (older than its freshness window)."
            )
        else:
            availability_note = "Fresh verified market observation is available."
    else:
        non_verified = [
            obs for obs in (latest_estimate, latest_unverified_or_demo) if obs is not None
        ]
        has_fresh = any(obs.freshness_status == PriceFreshnessStatus.FRESH for obs in non_verified)
        overall_status = PriceFreshnessStatus.FRESH if has_fresh else PriceFreshnessStatus.STALE
        availability_note = (
            "No verified market price is available. Showing clearly labelled non-verified "
            "(estimated, unverified, or demo) reference data only."
        )

    return ProductPriceSummaryResponse(
        product_id=product.id,
        product_slug=product.slug,
        product_name=product.name,
        default_unit=ProduceUnit(product.default_unit),
        overall_status=overall_status,
        availability_note=availability_note,
        latest_verified=latest_verified,
        latest_estimate=latest_estimate,
        latest_unverified_or_demo=latest_unverified_or_demo,
        total_observations=total_observations,
    )
