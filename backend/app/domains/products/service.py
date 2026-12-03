"""Product taxonomy and farmer listing lifecycle service layer."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.errors import AppError
from app.core.pagination import (
    decode_sort_cursor,
    decode_timestamp_cursor,
    encode_sort_cursor,
    encode_timestamp_cursor,
)
from app.domains.notifications.service import dispatch_notification
from app.domains.products.models import (
    Listing,
    ListingAvailabilityStatus,
    ListingInventory,
    ListingModerationStatus,
    ProduceUnit,
    Product,
)
from app.domains.products.schemas import (
    AdminListingListResponse,
    AdminListingModerationRequest,
    AdminListingResponse,
    FarmerListingCreateRequest,
    FarmerListingListResponse,
    FarmerListingResponse,
    FarmerListingUpdateRequest,
    PublicListingListResponse,
    PublicListingResponse,
)
from app.domains.users.models import Profile

ALLOWED_PUBLIC_SORTS = frozenset({"-created_at", "created_at", "price_minor", "-price_minor"})


def list_active_products(
    db: Session,
    *,
    category: str | None = None,
) -> list[Product]:
    """Return active produce taxonomy entries ordered by category and name."""
    stmt = select(Product).where(Product.is_active.is_(True))
    if category is not None and category.strip():
        stmt = stmt.where(Product.category == category.strip())
    stmt = stmt.order_by(Product.category.asc(), Product.name.asc())
    return list(db.scalars(stmt).all())


def _to_farmer_listing_response(
    listing: Listing,
    product: Product,
    inventory: ListingInventory,
) -> FarmerListingResponse:
    return FarmerListingResponse(
        id=listing.id,
        farmer_id=listing.farmer_id,
        product_id=listing.product_id,
        product_slug=product.slug,
        product_name=product.name,
        product_category=product.category,
        title=listing.title,
        description=listing.description,
        price_minor=listing.price_minor,
        currency=listing.currency,
        unit=ProduceUnit(listing.unit),
        available_quantity=inventory.available_quantity,
        reserved_quantity=inventory.reserved_quantity,
        quality_grade=listing.quality_grade,
        harvest_date=listing.harvest_date,
        availability_status=ListingAvailabilityStatus(listing.availability_status),
        moderation_status=ListingModerationStatus(listing.moderation_status),
        moderation_reason=listing.moderation_reason,
        location_label=listing.location_label,
        media_keys=list(listing.media_keys),
        created_at=listing.created_at,
        updated_at=listing.updated_at,
    )


def _get_owned_listing_tuple(
    db: Session,
    *,
    farmer_id: UUID,
    listing_id: UUID,
) -> tuple[Listing, Product, ListingInventory]:
    row = db.execute(
        select(Listing, Product, ListingInventory)
        .join(Product, Product.id == Listing.product_id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .where(Listing.id == listing_id, Listing.farmer_id == farmer_id)
    ).first()
    if row is None:
        raise AppError(
            code="not_found",
            message="Listing not found.",
            status_code=404,
        )
    return row[0], row[1], row[2]


def create_farmer_listing(
    db: Session,
    *,
    farmer_id: UUID,
    payload: FarmerListingCreateRequest,
) -> FarmerListingResponse:
    """Atomically create a farmer's produce listing and initial inventory row."""
    product = db.scalar(
        select(Product).where(Product.id == payload.product_id, Product.is_active.is_(True))
    )
    if product is None:
        raise AppError(
            code="not_found",
            message="Selected produce product does not exist or is inactive.",
            status_code=404,
        )

    listing = Listing(
        farmer_id=farmer_id,
        product_id=product.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        price_minor=payload.price_minor,
        currency=payload.currency,
        unit=payload.unit.value,
        quality_grade=payload.quality_grade.strip() if payload.quality_grade else None,
        harvest_date=payload.harvest_date,
        availability_status=payload.availability_status,
        moderation_status=ListingModerationStatus.PENDING_REVIEW.value,
        location_label=payload.location_label.strip(),
        media_keys=[],
    )
    db.add(listing)
    db.flush()

    inventory = ListingInventory(
        listing_id=listing.id,
        available_quantity=payload.available_quantity,
        reserved_quantity=Decimal("0.000"),
        unit=payload.unit.value,
    )
    db.add(inventory)

    record_audit_event(
        db,
        actor_id=farmer_id,
        action="listing.create",
        target_type="listing",
        target_id=listing.id,
        payload={
            "product_slug": product.slug,
            "price_minor": listing.price_minor,
            "currency": listing.currency,
            "unit": listing.unit,
            "available_quantity": str(inventory.available_quantity),
            "availability_status": listing.availability_status,
            "moderation_status": listing.moderation_status,
        },
    )
    db.commit()
    db.refresh(listing)
    db.refresh(inventory)
    return _to_farmer_listing_response(listing, product, inventory)


def list_farmer_listings(
    db: Session,
    *,
    farmer_id: UUID,
    limit: int = 20,
    cursor: str | None = None,
    availability_status: ListingAvailabilityStatus | None = None,
    moderation_status: ListingModerationStatus | None = None,
) -> FarmerListingListResponse:
    """Return a cursor-paginated list of the authenticated farmer's own listings."""
    stmt = (
        select(Listing, Product, ListingInventory)
        .join(Product, Product.id == Listing.product_id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .where(Listing.farmer_id == farmer_id)
    )

    if availability_status is not None:
        stmt = stmt.where(Listing.availability_status == availability_status.value)
    if moderation_status is not None:
        stmt = stmt.where(Listing.moderation_status == moderation_status.value)

    if cursor is not None:
        cursor_created_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                Listing.created_at < cursor_created_at,
                and_(Listing.created_at == cursor_created_at, Listing.id < cursor_id),
            )
        )

    stmt = stmt.order_by(Listing.created_at.desc(), Listing.id.desc()).limit(limit + 1)
    rows = db.execute(stmt).all()

    has_more = len(rows) > limit
    page_rows = rows[:limit]
    items = [_to_farmer_listing_response(row[0], row[1], row[2]) for row in page_rows]

    next_cursor: str | None = None
    if has_more and page_rows:
        last_listing = page_rows[-1][0]
        next_cursor = encode_timestamp_cursor(
            created_at=last_listing.created_at,
            item_id=last_listing.id,
        )

    return FarmerListingListResponse(items=items, next_cursor=next_cursor)


def get_farmer_listing(
    db: Session,
    *,
    farmer_id: UUID,
    listing_id: UUID,
) -> FarmerListingResponse:
    """Return a single listing owned by the authenticated farmer (404 otherwise)."""
    listing, product, inventory = _get_owned_listing_tuple(
        db, farmer_id=farmer_id, listing_id=listing_id
    )
    return _to_farmer_listing_response(listing, product, inventory)


def update_farmer_listing(
    db: Session,
    *,
    farmer_id: UUID,
    listing_id: UUID,
    payload: FarmerListingUpdateRequest,
) -> FarmerListingResponse:
    """Partially update a farmer's own listing and inventory in one transaction."""
    listing, product, inventory = _get_owned_listing_tuple(
        db, farmer_id=farmer_id, listing_id=listing_id
    )
    if listing.availability_status == ListingAvailabilityStatus.ARCHIVED.value:
        raise AppError(
            code="conflict",
            message="Archived listings cannot be modified.",
            status_code=409,
        )

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return _to_farmer_listing_response(listing, product, inventory)

    now = datetime.now(UTC)
    if "title" in changes and payload.title is not None:
        listing.title = payload.title.strip()
    if "description" in changes:
        listing.description = payload.description.strip() if payload.description else None
    if "price_minor" in changes and payload.price_minor is not None:
        listing.price_minor = payload.price_minor
    if "unit" in changes and payload.unit is not None:
        listing.unit = payload.unit.value
        inventory.unit = payload.unit.value
        inventory.updated_at = now
    if "available_quantity" in changes and payload.available_quantity is not None:
        inventory.available_quantity = payload.available_quantity
        inventory.updated_at = now
    if "quality_grade" in changes:
        listing.quality_grade = payload.quality_grade.strip() if payload.quality_grade else None
    if "harvest_date" in changes:
        listing.harvest_date = payload.harvest_date
    if "location_label" in changes and payload.location_label is not None:
        listing.location_label = payload.location_label.strip()
    if "availability_status" in changes and payload.availability_status is not None:
        listing.availability_status = payload.availability_status.value

    listing.updated_at = now
    record_audit_event(
        db,
        actor_id=farmer_id,
        action="listing.update",
        target_type="listing",
        target_id=listing.id,
        payload={"changed_fields": sorted(changes.keys())},
    )
    db.commit()
    db.refresh(listing)
    db.refresh(inventory)
    return _to_farmer_listing_response(listing, product, inventory)


def pause_farmer_listing(
    db: Session,
    *,
    farmer_id: UUID,
    listing_id: UUID,
) -> FarmerListingResponse:
    """Pause an active or draft listing owned by the farmer."""
    listing, product, inventory = _get_owned_listing_tuple(
        db, farmer_id=farmer_id, listing_id=listing_id
    )
    previous = listing.availability_status
    if previous not in (
        ListingAvailabilityStatus.AVAILABLE.value,
        ListingAvailabilityStatus.DRAFT.value,
    ):
        raise AppError(
            code="conflict",
            message=f"Cannot pause a listing in '{previous}' status.",
            status_code=409,
        )

    listing.availability_status = ListingAvailabilityStatus.PAUSED.value
    listing.updated_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_id=farmer_id,
        action="listing.pause",
        target_type="listing",
        target_id=listing.id,
        payload={"from_status": previous, "to_status": listing.availability_status},
    )
    db.commit()
    db.refresh(listing)
    return _to_farmer_listing_response(listing, product, inventory)


def resume_farmer_listing(
    db: Session,
    *,
    farmer_id: UUID,
    listing_id: UUID,
) -> FarmerListingResponse:
    """Resume a paused or draft listing owned by the farmer back to available."""
    listing, product, inventory = _get_owned_listing_tuple(
        db, farmer_id=farmer_id, listing_id=listing_id
    )
    previous = listing.availability_status
    if previous not in (
        ListingAvailabilityStatus.PAUSED.value,
        ListingAvailabilityStatus.DRAFT.value,
    ):
        raise AppError(
            code="conflict",
            message=f"Cannot resume a listing in '{previous}' status.",
            status_code=409,
        )

    listing.availability_status = ListingAvailabilityStatus.AVAILABLE.value
    listing.updated_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_id=farmer_id,
        action="listing.resume",
        target_type="listing",
        target_id=listing.id,
        payload={"from_status": previous, "to_status": listing.availability_status},
    )
    db.commit()
    db.refresh(listing)
    return _to_farmer_listing_response(listing, product, inventory)


def _to_public_listing_response(
    listing: Listing,
    product: Product,
    inventory: ListingInventory,
    profile: Profile | None,
) -> PublicListingResponse:
    farmer_display_name = "Local Farmer"
    if profile is not None:
        if profile.farm_name and profile.farm_name.strip():
            farmer_display_name = profile.farm_name.strip()
        elif profile.full_name and profile.full_name.strip():
            farmer_display_name = profile.full_name.strip()

    return PublicListingResponse(
        id=listing.id,
        product_id=listing.product_id,
        product_slug=product.slug,
        product_name=product.name,
        product_category=product.category,
        title=listing.title,
        description=listing.description,
        price_minor=listing.price_minor,
        currency=listing.currency,
        unit=ProduceUnit(listing.unit),
        available_quantity=inventory.available_quantity,
        quality_grade=listing.quality_grade,
        harvest_date=listing.harvest_date,
        location_label=listing.location_label,
        farmer_display_name=farmer_display_name,
        media_keys=list(listing.media_keys),
        created_at=listing.created_at,
        updated_at=listing.updated_at,
    )


def list_public_listings(
    db: Session,
    *,
    limit: int = 20,
    cursor: str | None = None,
    product_id: UUID | None = None,
    category: str | None = None,
    unit: ProduceUnit | None = None,
    min_price_minor: int | None = None,
    max_price_minor: int | None = None,
    q: str | None = None,
    sort: str = "-created_at",
) -> PublicListingListResponse:
    """Return cursor-paginated consumer-eligible listings (approved, available, in stock)."""
    if sort not in ALLOWED_PUBLIC_SORTS:
        raise AppError(
            code="validation_error",
            message=(
                f"Unsupported sort '{sort}'. Allowed values: "
                "-created_at, created_at, price_minor, -price_minor."
            ),
            status_code=422,
        )
    if (
        min_price_minor is not None
        and max_price_minor is not None
        and min_price_minor > max_price_minor
    ):
        raise AppError(
            code="validation_error",
            message="min_price_minor cannot be greater than max_price_minor.",
            status_code=422,
        )

    stmt = (
        select(Listing, Product, ListingInventory, Profile)
        .join(Product, Product.id == Listing.product_id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .outerjoin(Profile, Profile.user_id == Listing.farmer_id)
        .where(
            Listing.moderation_status == ListingModerationStatus.APPROVED.value,
            Listing.availability_status == ListingAvailabilityStatus.AVAILABLE.value,
            ListingInventory.available_quantity > Decimal("0"),
            Product.is_active.is_(True),
        )
    )

    if product_id is not None:
        stmt = stmt.where(Listing.product_id == product_id)
    if category is not None and category.strip():
        stmt = stmt.where(Product.category == category.strip())
    if unit is not None:
        stmt = stmt.where(Listing.unit == unit.value)
    if min_price_minor is not None:
        stmt = stmt.where(Listing.price_minor >= min_price_minor)
    if max_price_minor is not None:
        stmt = stmt.where(Listing.price_minor <= max_price_minor)
    if q is not None and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Listing.title.ilike(pattern), Product.name.ilike(pattern)))

    if cursor is not None:
        sort_value, cursor_id = decode_sort_cursor(cursor, expected_sort=sort)
        if sort == "-created_at":
            cursor_dt = datetime.fromisoformat(str(sort_value))
            stmt = stmt.where(
                or_(
                    Listing.created_at < cursor_dt,
                    and_(Listing.created_at == cursor_dt, Listing.id < cursor_id),
                )
            )
        elif sort == "created_at":
            cursor_dt = datetime.fromisoformat(str(sort_value))
            stmt = stmt.where(
                or_(
                    Listing.created_at > cursor_dt,
                    and_(Listing.created_at == cursor_dt, Listing.id > cursor_id),
                )
            )
        elif sort == "price_minor":
            cursor_price = int(sort_value)
            stmt = stmt.where(
                or_(
                    Listing.price_minor > cursor_price,
                    and_(Listing.price_minor == cursor_price, Listing.id > cursor_id),
                )
            )
        else:  # -price_minor
            cursor_price = int(sort_value)
            stmt = stmt.where(
                or_(
                    Listing.price_minor < cursor_price,
                    and_(Listing.price_minor == cursor_price, Listing.id < cursor_id),
                )
            )

    if sort == "-created_at":
        stmt = stmt.order_by(Listing.created_at.desc(), Listing.id.desc())
    elif sort == "created_at":
        stmt = stmt.order_by(Listing.created_at.asc(), Listing.id.asc())
    elif sort == "price_minor":
        stmt = stmt.order_by(Listing.price_minor.asc(), Listing.id.asc())
    else:  # -price_minor
        stmt = stmt.order_by(Listing.price_minor.desc(), Listing.id.desc())

    rows = db.execute(stmt.limit(limit + 1)).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]

    items = [_to_public_listing_response(row[0], row[1], row[2], row[3]) for row in page_rows]
    next_cursor: str | None = None
    if has_more and page_rows:
        last_listing = page_rows[-1][0]
        last_val: str | int = (
            last_listing.price_minor
            if sort in ("price_minor", "-price_minor")
            else last_listing.created_at.isoformat()
        )
        next_cursor = encode_sort_cursor(
            sort=sort,
            sort_value=last_val,
            item_id=last_listing.id,
        )

    return PublicListingListResponse(items=items, next_cursor=next_cursor)


def get_public_listing(
    db: Session,
    *,
    listing_id: UUID,
) -> PublicListingResponse:
    """Return a single consumer-eligible listing, or 404 if hidden/unapproved/unavailable."""
    row = db.execute(
        select(Listing, Product, ListingInventory, Profile)
        .join(Product, Product.id == Listing.product_id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .outerjoin(Profile, Profile.user_id == Listing.farmer_id)
        .where(
            Listing.id == listing_id,
            Listing.moderation_status == ListingModerationStatus.APPROVED.value,
            Listing.availability_status == ListingAvailabilityStatus.AVAILABLE.value,
            ListingInventory.available_quantity > Decimal("0"),
            Product.is_active.is_(True),
        )
    ).first()
    if row is None:
        raise AppError(
            code="not_found",
            message="Listing not found.",
            status_code=404,
        )
    return _to_public_listing_response(row[0], row[1], row[2], row[3])


def _farmer_display_name(profile: Profile | None) -> str:
    if profile is not None:
        if profile.farm_name and profile.farm_name.strip():
            return profile.farm_name.strip()
        if profile.full_name and profile.full_name.strip():
            return profile.full_name.strip()
    return "Local Farmer"


def _to_admin_listing_response(
    listing: Listing,
    product: Product,
    inventory: ListingInventory,
    profile: Profile | None,
) -> AdminListingResponse:
    base = _to_farmer_listing_response(listing, product, inventory)
    return AdminListingResponse(
        **base.model_dump(),
        farmer_display_name=_farmer_display_name(profile),
    )


def list_admin_listings(
    db: Session,
    *,
    limit: int = 20,
    cursor: str | None = None,
    moderation_status: ListingModerationStatus | None = None,
    availability_status: ListingAvailabilityStatus | None = None,
) -> AdminListingListResponse:
    """Return cursor-paginated listings for the admin moderation queue."""
    stmt = (
        select(Listing, Product, ListingInventory, Profile)
        .join(Product, Product.id == Listing.product_id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .outerjoin(Profile, Profile.user_id == Listing.farmer_id)
    )

    if moderation_status is not None:
        stmt = stmt.where(Listing.moderation_status == moderation_status.value)
    if availability_status is not None:
        stmt = stmt.where(Listing.availability_status == availability_status.value)

    if cursor is not None:
        cursor_created_at, cursor_id = decode_timestamp_cursor(cursor)
        stmt = stmt.where(
            or_(
                Listing.created_at < cursor_created_at,
                and_(Listing.created_at == cursor_created_at, Listing.id < cursor_id),
            )
        )

    rows = db.execute(
        stmt.order_by(Listing.created_at.desc(), Listing.id.desc()).limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    items = [_to_admin_listing_response(r[0], r[1], r[2], r[3]) for r in page_rows]

    next_cursor: str | None = None
    if has_more and page_rows:
        last_listing = page_rows[-1][0]
        next_cursor = encode_timestamp_cursor(
            created_at=last_listing.created_at,
            item_id=last_listing.id,
        )

    return AdminListingListResponse(items=items, next_cursor=next_cursor)


_MODERATION_ACTION_TO_STATUS: dict[str, ListingModerationStatus] = {
    "approve": ListingModerationStatus.APPROVED,
    "reject": ListingModerationStatus.REJECTED,
    "pause_by_admin": ListingModerationStatus.PAUSED_BY_ADMIN,
}


def moderate_listing(
    db: Session,
    *,
    admin_id: UUID,
    listing_id: UUID,
    payload: AdminListingModerationRequest,
) -> AdminListingResponse:
    """Apply an audited admin moderation decision to a listing."""
    row = db.execute(
        select(Listing, Product, ListingInventory, Profile)
        .join(Product, Product.id == Listing.product_id)
        .join(ListingInventory, ListingInventory.listing_id == Listing.id)
        .outerjoin(Profile, Profile.user_id == Listing.farmer_id)
        .where(Listing.id == listing_id)
    ).first()
    if row is None:
        raise AppError(
            code="not_found",
            message="Listing not found.",
            status_code=404,
        )

    listing, product, inventory, profile = row[0], row[1], row[2], row[3]

    if listing.availability_status == ListingAvailabilityStatus.ARCHIVED.value:
        raise AppError(
            code="conflict",
            message="Archived listings cannot be moderated.",
            status_code=409,
        )

    cleaned_reason = payload.reason.strip() if payload.reason else None
    if payload.action in ("reject", "pause_by_admin") and not cleaned_reason:
        raise AppError(
            code="validation_error",
            message=f"A non-empty reason is required to {payload.action} a listing.",
            status_code=422,
        )

    target_status = _MODERATION_ACTION_TO_STATUS[payload.action].value
    previous_status = listing.moderation_status
    if previous_status == target_status:
        raise AppError(
            code="conflict",
            message=f"Listing is already in '{target_status}' moderation status.",
            status_code=409,
        )

    listing.moderation_status = target_status
    listing.moderation_reason = cleaned_reason if payload.action != "approve" else None
    listing.updated_at = datetime.now(UTC)

    record_audit_event(
        db,
        actor_id=admin_id,
        action=f"listing.moderate.{payload.action}",
        target_type="listing",
        target_id=listing.id,
        payload={
            "from_status": previous_status,
            "to_status": target_status,
            "reason": cleaned_reason,
        },
    )
    dispatch_notification(
        db,
        user_id=listing.farmer_id,
        event_type="listing.moderated",
        context={
            "listing_id": str(listing.id),
            "listing_title": listing.title,
            "moderation_status": target_status,
            "reason": cleaned_reason,
        },
        commit=False,
    )
    db.commit()
    db.refresh(listing)
    return _to_admin_listing_response(listing, product, inventory, profile)
