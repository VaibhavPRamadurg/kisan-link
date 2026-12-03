"""service areas, delivery batches, and delivery assignments with Supabase RLS

Revision ID: 0007_logistics_delivery
Revises: 0006_orders_and_payments
Create Date: 2026-12-04 00:11:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_logistics_delivery"
down_revision: str | None = "0006_orders_and_payments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_VALID_HANDLING = "('ambient', 'chilled', 'fragile')"
_VALID_BATCH_STATUS = "('planned', 'assigned', 'dispatched', 'completed', 'cancelled')"
_VALID_ASSIGNMENT_STATUS = (
    "('requested', 'eligible', 'assigned', 'dispatched', 'delivered', "
    "'failed', 'unavailable', 'cancelled')"
)


def upgrade() -> None:
    op.create_table(
        "service_areas",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column(
            "postal_prefixes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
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
        sa.PrimaryKeyConstraint("id", name="pk_service_areas"),
        sa.UniqueConstraint("slug", name="uq_service_areas_slug"),
    )
    op.create_index("ix_service_areas_slug", "service_areas", ["slug"], unique=True)
    op.create_index(
        "ix_service_areas_state_district",
        "service_areas",
        ["state", "district"],
        unique=False,
    )

    op.create_table(
        "delivery_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_area_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_code", sa.String(length=64), nullable=False),
        sa.Column("route_label", sa.String(length=160), nullable=False),
        sa.Column("window_start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("max_weight_kg", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column(
            "reserved_weight_kg",
            sa.Numeric(precision=10, scale=3),
            nullable=False,
            server_default=sa.text("0.000"),
        ),
        sa.Column("max_orders", sa.Integer(), nullable=False),
        sa.Column(
            "assigned_orders_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "handling_mode",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'ambient'"),
        ),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'planned'"),
        ),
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
            "window_end_at > window_start_at",
            name="ck_delivery_batches_valid_delivery_window",
        ),
        sa.CheckConstraint("max_weight_kg > 0", name="ck_delivery_batches_positive_max_weight_kg"),
        sa.CheckConstraint(
            "reserved_weight_kg >= 0",
            name="ck_delivery_batches_non_negative_reserved_weight_kg",
        ),
        sa.CheckConstraint(
            "reserved_weight_kg <= max_weight_kg",
            name="ck_delivery_batches_weight_within_capacity",
        ),
        sa.CheckConstraint("max_orders > 0", name="ck_delivery_batches_positive_max_orders"),
        sa.CheckConstraint(
            "assigned_orders_count >= 0",
            name="ck_delivery_batches_non_negative_assigned_orders",
        ),
        sa.CheckConstraint(
            "assigned_orders_count <= max_orders",
            name="ck_delivery_batches_orders_within_capacity",
        ),
        sa.CheckConstraint(
            f"handling_mode IN {_VALID_HANDLING}",
            name="ck_delivery_batches_valid_handling_mode",
        ),
        sa.CheckConstraint(
            f"status IN {_VALID_BATCH_STATUS}",
            name="ck_delivery_batches_valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["service_area_id"],
            ["service_areas.id"],
            name="fk_delivery_batches_service_area_id_service_areas",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_delivery_batches_created_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_batches"),
        sa.UniqueConstraint("batch_code", name="uq_delivery_batches_batch_code"),
    )
    op.create_index(
        "ix_delivery_batches_service_area_id",
        "delivery_batches",
        ["service_area_id"],
        unique=False,
    )
    op.create_index(
        "ix_delivery_batches_batch_code", "delivery_batches", ["batch_code"], unique=True
    )
    op.create_index("ix_delivery_batches_status", "delivery_batches", ["status"], unique=False)
    op.create_index(
        "ix_delivery_batches_area_window",
        "delivery_batches",
        ["service_area_id", "window_start_at"],
        unique=False,
    )
    op.create_index(
        "ix_delivery_batches_status_window",
        "delivery_batches",
        ["status", "window_start_at"],
        unique=False,
    )

    op.create_table(
        "delivery_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'requested'"),
        ),
        sa.Column("estimated_weight_kg", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column(
            "handling_requirement",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'ambient'"),
        ),
        sa.Column("requested_window_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_window_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "eligibility_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("assigned_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status_notes", sa.Text(), nullable=True),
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
            "estimated_weight_kg > 0",
            name="ck_delivery_assignments_positive_estimated_weight_kg",
        ),
        sa.CheckConstraint(
            f"handling_requirement IN {_VALID_HANDLING}",
            name="ck_delivery_assignments_valid_handling_requirement",
        ),
        sa.CheckConstraint(
            f"status IN {_VALID_ASSIGNMENT_STATUS}",
            name="ck_delivery_assignments_valid_status",
        ),
        sa.CheckConstraint(
            "(requested_window_start_at IS NULL AND requested_window_end_at IS NULL) OR "
            "(requested_window_start_at IS NOT NULL AND requested_window_end_at IS NOT NULL "
            "AND requested_window_end_at > requested_window_start_at)",
            name="ck_delivery_assignments_valid_requested_window",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_delivery_assignments_order_id_orders",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["delivery_batches.id"],
            name="fk_delivery_assignments_batch_id_delivery_batches",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name="fk_delivery_assignments_assigned_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_assignments"),
        sa.UniqueConstraint("order_id", name="uq_delivery_assignments_order_id"),
    )
    op.create_index(
        "ix_delivery_assignments_order_id",
        "delivery_assignments",
        ["order_id"],
        unique=True,
    )
    op.create_index(
        "ix_delivery_assignments_batch_id",
        "delivery_assignments",
        ["batch_id"],
        unique=False,
    )
    op.create_index(
        "ix_delivery_assignments_status",
        "delivery_assignments",
        ["status"],
        unique=False,
    )

    # Mandatory Supabase RLS defense-in-depth per ADR 0004 (no anon/authenticated policies).
    op.execute("ALTER TABLE public.service_areas ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.delivery_batches ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.delivery_assignments ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_index("ix_delivery_assignments_status", table_name="delivery_assignments")
    op.drop_index("ix_delivery_assignments_batch_id", table_name="delivery_assignments")
    op.drop_index("ix_delivery_assignments_order_id", table_name="delivery_assignments")
    op.drop_table("delivery_assignments")

    op.drop_index("ix_delivery_batches_status_window", table_name="delivery_batches")
    op.drop_index("ix_delivery_batches_area_window", table_name="delivery_batches")
    op.drop_index("ix_delivery_batches_status", table_name="delivery_batches")
    op.drop_index("ix_delivery_batches_batch_code", table_name="delivery_batches")
    op.drop_index("ix_delivery_batches_service_area_id", table_name="delivery_batches")
    op.drop_table("delivery_batches")

    op.drop_index("ix_service_areas_state_district", table_name="service_areas")
    op.drop_index("ix_service_areas_slug", table_name="service_areas")
    op.drop_table("service_areas")
