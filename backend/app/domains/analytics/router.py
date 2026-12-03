"""Privacy-aware aggregate analytics routes for Admins and Farmers.

Privacy invariant: all metrics are aggregate counts and simulated monetary totals.
Zero personal emails, phone numbers, street addresses, or exact coordinates are returned.
"""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.auth.dependencies import require_roles
from app.domains.auth.models import User, UserRole
from app.domains.crop_id.models import CropIdentificationRequest
from app.domains.logistics.models import DeliveryAssignment, DeliveryBatch
from app.domains.orders.models import Order, OrderLine, OrderStatus
from app.domains.pricing.models import PriceObservation
from app.domains.products.models import Listing, ListingModerationStatus

router = APIRouter(prefix="/analytics", tags=["analytics"])

PRIVACY_NOTE = (
    "Aggregate operational metrics only. Personal contact details and exact farm/delivery "
    "coordinates are excluded. Monetary totals reflect simulated Phase 5 payments only."
)


class AdminAnalyticsSummary(BaseModel):
    users_by_role: dict[str, int]
    listings_by_moderation_status: dict[str, int]
    orders_by_status: dict[str, int]
    simulated_gmv_minor: int
    currency: str
    price_observations_by_status: dict[str, int]
    crop_id_requests_total: int
    delivery_batches_by_status: dict[str, int]
    delivery_assignments_by_status: dict[str, int]
    privacy_note: str = PRIVACY_NOTE


class FarmerAnalyticsSummary(BaseModel):
    total_listings: int
    approved_listings: int
    pending_review_listings: int
    order_lines_count: int
    confirmed_or_completed_lines_count: int
    simulated_sales_minor: int
    total_quantity_sold: Decimal
    currency: str
    privacy_note: str = PRIVACY_NOTE


def _group_counts(db: Session, column: object) -> dict[str, int]:
    rows = db.execute(select(column, func.count()).group_by(column)).all()  # type: ignore[call-overload]
    return {str(key): int(count) for key, count in rows if key is not None}


@router.get(
    "/admin/summary",
    response_model=AdminAnalyticsSummary,
    summary="Privacy-aware platform-wide aggregate analytics (Admin only)",
)
def get_admin_analytics_summary(
    _admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> AdminAnalyticsSummary:
    confirmed_statuses = (
        OrderStatus.CONFIRMED.value,
        OrderStatus.PREPARING.value,
        OrderStatus.READY_FOR_PICKUP_OR_DELIVERY.value,
        OrderStatus.COMPLETED.value,
    )
    simulated_gmv = (
        db.scalar(
            select(func.coalesce(func.sum(Order.total_minor), 0)).where(
                Order.status.in_(confirmed_statuses)
            )
        )
        or 0
    )
    crop_id_total = db.scalar(select(func.count(CropIdentificationRequest.id))) or 0

    return AdminAnalyticsSummary(
        users_by_role=_group_counts(db, User.role),
        listings_by_moderation_status=_group_counts(db, Listing.moderation_status),
        orders_by_status=_group_counts(db, Order.status),
        simulated_gmv_minor=int(simulated_gmv),
        currency="INR",
        price_observations_by_status=_group_counts(db, PriceObservation.verification_status),
        crop_id_requests_total=int(crop_id_total),
        delivery_batches_by_status=_group_counts(db, DeliveryBatch.status),
        delivery_assignments_by_status=_group_counts(db, DeliveryAssignment.status),
    )


@router.get(
    "/farmer/summary",
    response_model=FarmerAnalyticsSummary,
    summary="Aggregate listing and simulated sales metrics for the signed-in farmer",
)
def get_farmer_analytics_summary(
    farmer: Annotated[User, Depends(require_roles(UserRole.FARMER))],
    db: Annotated[Session, Depends(get_db)],
) -> FarmerAnalyticsSummary:
    total_listings = (
        db.scalar(select(func.count(Listing.id)).where(Listing.farmer_id == farmer.id)) or 0
    )
    approved_listings = (
        db.scalar(
            select(func.count(Listing.id)).where(
                Listing.farmer_id == farmer.id,
                Listing.moderation_status == ListingModerationStatus.APPROVED.value,
            )
        )
        or 0
    )
    pending_listings = (
        db.scalar(
            select(func.count(Listing.id)).where(
                Listing.farmer_id == farmer.id,
                Listing.moderation_status == ListingModerationStatus.PENDING_REVIEW.value,
            )
        )
        or 0
    )
    total_lines = (
        db.scalar(select(func.count(OrderLine.id)).where(OrderLine.farmer_id == farmer.id)) or 0
    )

    confirmed_statuses = (
        OrderStatus.CONFIRMED.value,
        OrderStatus.PREPARING.value,
        OrderStatus.READY_FOR_PICKUP_OR_DELIVERY.value,
        OrderStatus.COMPLETED.value,
    )
    sales_row = db.execute(
        select(
            func.count(OrderLine.id),
            func.coalesce(func.sum(OrderLine.line_total_minor), 0),
            func.coalesce(func.sum(OrderLine.quantity), Decimal("0.000")),
        )
        .join(Order, Order.id == OrderLine.order_id)
        .where(
            OrderLine.farmer_id == farmer.id,
            Order.status.in_(confirmed_statuses),
        )
    ).one()

    return FarmerAnalyticsSummary(
        total_listings=int(total_listings),
        approved_listings=int(approved_listings),
        pending_review_listings=int(pending_listings),
        order_lines_count=int(total_lines),
        confirmed_or_completed_lines_count=int(sales_row[0] or 0),
        simulated_sales_minor=int(sales_row[1] or 0),
        total_quantity_sold=Decimal(str(sales_row[2] or "0.000")),
        currency="INR",
    )
