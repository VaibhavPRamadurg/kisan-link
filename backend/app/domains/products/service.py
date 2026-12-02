from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.products.models import Product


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
