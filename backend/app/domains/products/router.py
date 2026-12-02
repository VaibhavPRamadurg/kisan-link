from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.domains.products.schemas import ProductListResponse, ProductResponse
from app.domains.products.service import list_active_products

router = APIRouter(prefix="/products", tags=["products"])


@router.get(
    "",
    response_model=ProductListResponse,
    summary="List active produce taxonomy entries",
    description=(
        "Returns the canonical produce taxonomy (vegetables, fruits, grains, pulses, spices) "
        "used to classify farmer listings. Optionally filter by exact category."
    ),
)
def get_products(
    db: Annotated[Session, Depends(get_db)],
    category: Annotated[
        str | None,
        Query(
            max_length=64,
            description="Optional exact category filter (e.g. Vegetables, Fruits).",
        ),
    ] = None,
) -> ProductListResponse:
    products = list_active_products(db, category=category)
    return ProductListResponse(
        items=[ProductResponse.model_validate(product) for product in products]
    )
