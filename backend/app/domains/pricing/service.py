"""Service layer for Price Intelligence sources and append-only observations.

Domain invariants enforced here:
- Only admins may create price sources or ingest observations via admin endpoints.
- A `demo` or `estimated` price source can never record a `verified` observation.
- Observations are strictly append-only: ingesting an estimate or demo row never
  mutates or overwrites an existing verified observation.
- Every admin source creation and observation ingestion records an `AuditEvent`.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.domains.auth.models import User
from app.domains.pricing.freshness import compute_age_hours, compute_freshness
from app.domains.pricing.models import (
    PriceObservation,
    PriceSource,
    PriceSourceKind,
    PriceVerificationStatus,
)
from app.domains.pricing.schemas import (
    PriceObservationCreateRequest,
    PriceObservationResponse,
    PriceSourceCreateRequest,
)
from app.domains.products.models import ProduceUnit, Product


def serialize_observation(
    observation: PriceObservation,
    *,
    product: Product,
    source: PriceSource,
    now: datetime | None = None,
) -> PriceObservationResponse:
    """Build a provenance-complete API response with computed freshness."""
    ref_now = now or datetime.now(UTC)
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
        unit=ProduceUnit(observation.unit),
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
