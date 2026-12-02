"""price sources and market price observations with Supabase RLS

Revision ID: 0004_price_intelligence
Revises: 0003_products_and_listings
Create Date: 2026-12-03 01:42:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_price_intelligence"
down_revision: str | None = "0003_products_and_listings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_VALID_SOURCE_KINDS = "('verified_observed', 'manual', 'estimated', 'demo')"
_VALID_VERIFICATION = "('verified', 'unverified', 'estimated', 'demo')"
_VALID_UNITS = "('kg', 'g', 'quintal', 'bunch', 'piece', 'crate')"


def upgrade() -> None:
    op.create_table(
        "price_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("attribution_url", sa.String(length=500), nullable=True),
        sa.Column(
            "default_stale_after_hours",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("48"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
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
            f"source_kind IN {_VALID_SOURCE_KINDS}",
            name="ck_price_sources_valid_source_kind",
        ),
        sa.CheckConstraint(
            "default_stale_after_hours > 0",
            name="ck_price_sources_positive_default_stale_after_hours",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_price_sources_created_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_price_sources"),
        sa.UniqueConstraint("slug", name="uq_price_sources_slug"),
    )
    op.create_index("ix_price_sources_slug", "price_sources", ["slug"], unique=True)
    op.create_index("ix_price_sources_source_kind", "price_sources", ["source_kind"], unique=False)
    op.create_index(
        "ix_price_sources_created_by_user_id",
        "price_sources",
        ["created_by_user_id"],
        unique=False,
    )

    op.create_table(
        "price_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("price_minor", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            server_default=sa.text("'INR'"),
        ),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("market_name", sa.String(length=160), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "stale_after_hours",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("48"),
        ),
        sa.Column("estimate_method", sa.String(length=120), nullable=True),
        sa.Column("estimate_version", sa.String(length=64), nullable=True),
        sa.Column("confidence_score", sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column("input_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("price_minor > 0", name="ck_price_observations_positive_price_minor"),
        sa.CheckConstraint(
            "length(currency) = 3",
            name="ck_price_observations_valid_currency_code",
        ),
        sa.CheckConstraint(f"unit IN {_VALID_UNITS}", name="ck_price_observations_valid_unit"),
        sa.CheckConstraint(
            f"verification_status IN {_VALID_VERIFICATION}",
            name="ck_price_observations_valid_verification_status",
        ),
        sa.CheckConstraint(
            "stale_after_hours > 0",
            name="ck_price_observations_positive_stale_after_hours",
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="ck_price_observations_valid_confidence_score",
        ),
        sa.CheckConstraint(
            "(verification_status != 'estimated') OR "
            "(estimate_method IS NOT NULL AND estimate_version IS NOT NULL "
            "AND confidence_score IS NOT NULL AND input_summary IS NOT NULL)",
            name="ck_price_observations_estimate_requires_provenance",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_price_observations_product_id_products",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["price_sources.id"],
            name="fk_price_observations_source_id_price_sources",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_user_id"],
            ["users.id"],
            name="fk_price_observations_recorded_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_price_observations"),
    )
    op.create_index(
        "ix_price_observations_product_id",
        "price_observations",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        "ix_price_observations_source_id",
        "price_observations",
        ["source_id"],
        unique=False,
    )
    op.create_index(
        "ix_price_observations_verification_status",
        "price_observations",
        ["verification_status"],
        unique=False,
    )
    op.create_index(
        "ix_price_observations_recorded_by_user_id",
        "price_observations",
        ["recorded_by_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_price_observations_product_observed",
        "price_observations",
        ["product_id", "observed_at"],
        unique=False,
    )
    op.create_index(
        "ix_price_observations_product_status_observed",
        "price_observations",
        ["product_id", "verification_status", "observed_at"],
        unique=False,
    )
    op.create_index(
        "ix_price_observations_location_observed",
        "price_observations",
        ["state", "district", "observed_at"],
        unique=False,
    )

    # Mandatory Supabase RLS defense-in-depth per ADR 0004 (no anon/authenticated policies).
    op.execute("ALTER TABLE public.price_sources ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.price_observations ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_index("ix_price_observations_location_observed", table_name="price_observations")
    op.drop_index(
        "ix_price_observations_product_status_observed",
        table_name="price_observations",
    )
    op.drop_index("ix_price_observations_product_observed", table_name="price_observations")
    op.drop_index("ix_price_observations_recorded_by_user_id", table_name="price_observations")
    op.drop_index("ix_price_observations_verification_status", table_name="price_observations")
    op.drop_index("ix_price_observations_source_id", table_name="price_observations")
    op.drop_index("ix_price_observations_product_id", table_name="price_observations")
    op.drop_table("price_observations")

    op.drop_index("ix_price_sources_created_by_user_id", table_name="price_sources")
    op.drop_index("ix_price_sources_source_kind", table_name="price_sources")
    op.drop_index("ix_price_sources_slug", table_name="price_sources")
    op.drop_table("price_sources")
