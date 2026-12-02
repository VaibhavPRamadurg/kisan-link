from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domains.products.models import ProduceUnit


class MoneySchema(BaseModel):
    """Integer minor units paired with an ISO-4217 currency code."""

    amount_minor: int = Field(gt=0, description="Positive integer amount in minor currency units.")
    currency: str = Field(
        default="INR",
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
        description="Three-letter ISO-4217 currency code.",
    )


class QuantitySchema(BaseModel):
    """Explicit decimal quantity paired with a canonical produce unit."""

    amount: Decimal = Field(ge=Decimal("0"), max_digits=12, decimal_places=3)
    unit: ProduceUnit


class ProductResponse(BaseModel):
    """Read-only produce taxonomy item."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    category: str
    default_unit: ProduceUnit
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    """List envelope for active produce taxonomy entries."""

    items: list[ProductResponse]
