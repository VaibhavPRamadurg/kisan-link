"""produce taxonomy, listings, and listing inventory with Supabase RLS

Revision ID: 0003_products_and_listings
Revises: 0002_identity_and_audit
Create Date: 2026-12-03 01:15:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_products_and_listings"
down_revision: str | None = "0002_identity_and_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_VALID_UNITS = "('kg', 'g', 'quintal', 'bunch', 'piece', 'crate')"
_VALID_AVAILABILITY = "('draft', 'available', 'paused', 'sold_out', 'archived')"
_VALID_MODERATION = "('pending_review', 'approved', 'rejected', 'paused_by_admin')"


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("default_unit", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            f"default_unit IN {_VALID_UNITS}",
            name="ck_products_valid_default_unit",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_products"),
        sa.UniqueConstraint("slug", name="uq_products_slug"),
    )
    op.create_index("ix_products_slug", "products", ["slug"], unique=True)
    op.create_index("ix_products_category", "products", ["category"], unique=False)

    op.create_table(
        "listings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("farmer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            server_default=sa.text("'INR'"),
        ),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("quality_grade", sa.String(length=48), nullable=True),
        sa.Column("harvest_date", sa.Date(), nullable=True),
        sa.Column(
            "availability_status",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'available'"),
        ),
        sa.Column(
            "moderation_status",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'pending_review'"),
        ),
        sa.Column("moderation_reason", sa.Text(), nullable=True),
        sa.Column("location_label", sa.String(length=160), nullable=False),
        sa.Column(
            "media_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("price_minor > 0", name="ck_listings_positive_price_minor"),
        sa.CheckConstraint("length(currency) = 3", name="ck_listings_valid_currency_code"),
        sa.CheckConstraint(f"unit IN {_VALID_UNITS}", name="ck_listings_valid_unit"),
        sa.CheckConstraint(
            f"availability_status IN {_VALID_AVAILABILITY}",
            name="ck_listings_valid_availability_status",
        ),
        sa.CheckConstraint(
            f"moderation_status IN {_VALID_MODERATION}",
            name="ck_listings_valid_moderation_status",
        ),
        sa.ForeignKeyConstraint(
            ["farmer_id"],
            ["users.id"],
            name="fk_listings_farmer_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_listings_product_id_products",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_listings"),
    )
    op.create_index("ix_listings_farmer_id", "listings", ["farmer_id"], unique=False)
    op.create_index("ix_listings_product_id", "listings", ["product_id"], unique=False)
    op.create_index(
        "ix_listings_availability_status", "listings", ["availability_status"], unique=False
    )
    op.create_index(
        "ix_listings_moderation_status", "listings", ["moderation_status"], unique=False
    )
    op.create_index(
        "ix_listings_farmer_created", "listings", ["farmer_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_listings_public_catalog",
        "listings",
        ["moderation_status", "availability_status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_listings_product_price", "listings", ["product_id", "price_minor"], unique=False
    )

    op.create_table(
        "listing_inventory",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("available_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column(
            "reserved_quantity",
            sa.Numeric(precision=12, scale=3),
            nullable=False,
            server_default=sa.text("0.000"),
        ),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "available_quantity >= 0",
            name="ck_listing_inventory_non_negative_available_quantity",
        ),
        sa.CheckConstraint(
            "reserved_quantity >= 0",
            name="ck_listing_inventory_non_negative_reserved_quantity",
        ),
        sa.CheckConstraint(f"unit IN {_VALID_UNITS}", name="ck_listing_inventory_valid_unit"),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name="fk_listing_inventory_listing_id_listings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_listing_inventory"),
        sa.UniqueConstraint("listing_id", name="uq_listing_inventory_listing_id"),
    )
    op.create_index(
        "ix_listing_inventory_listing_id", "listing_inventory", ["listing_id"], unique=True
    )

    # Mandatory Supabase RLS defense-in-depth per ADR 0004 (no anon/authenticated policies).
    op.execute("ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.listings ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.listing_inventory ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_index("ix_listing_inventory_listing_id", table_name="listing_inventory")
    op.drop_table("listing_inventory")

    op.drop_index("ix_listings_product_price", table_name="listings")
    op.drop_index("ix_listings_public_catalog", table_name="listings")
    op.drop_index("ix_listings_farmer_created", table_name="listings")
    op.drop_index("ix_listings_moderation_status", table_name="listings")
    op.drop_index("ix_listings_availability_status", table_name="listings")
    op.drop_index("ix_listings_product_id", table_name="listings")
    op.drop_index("ix_listings_farmer_id", table_name="listings")
    op.drop_table("listings")

    op.drop_index("ix_products_category", table_name="products")
    op.drop_index("ix_products_slug", table_name="products")
    op.drop_table("products")
