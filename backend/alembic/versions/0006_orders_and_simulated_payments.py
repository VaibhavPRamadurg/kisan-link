"""cart, orders, immutable order lines, and simulated payments with Supabase RLS

Revision ID: 0006_orders_and_payments
Revises: 0005_crop_identification
Create Date: 2026-12-03 23:47:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_orders_and_payments"
down_revision: str | None = "0005_crop_identification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_VALID_UNITS = "('kg', 'g', 'quintal', 'bunch', 'piece', 'crate')"
_VALID_ORDER_STATUSES = (
    "('pending_simulated_payment', 'confirmed', 'preparing', "
    "'ready_for_pickup_or_delivery', 'completed', 'cancelled')"
)
_VALID_PAYMENT_STATUSES = (
    "('simulated_pending', 'simulated_succeeded', 'simulated_failed', "
    "'simulated_cancelled', 'simulated_refunded')"
)
_VALID_ATTEMPT_OUTCOMES = (
    "('simulated_succeeded', 'simulated_failed', 'simulated_cancelled', 'simulated_refunded')"
)


def upgrade() -> None:
    op.create_table(
        "carts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consumer_id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["consumer_id"],
            ["users.id"],
            name="fk_carts_consumer_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_carts"),
        sa.UniqueConstraint("consumer_id", name="uq_carts_consumer_id"),
    )
    op.create_index("ix_carts_consumer_id", "carts", ["consumer_id"], unique=True)

    op.create_table(
        "cart_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cart_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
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
        sa.CheckConstraint("quantity > 0", name="ck_cart_items_positive_quantity"),
        sa.ForeignKeyConstraint(
            ["cart_id"],
            ["carts.id"],
            name="fk_cart_items_cart_id_carts",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name="fk_cart_items_listing_id_listings",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_cart_items"),
        sa.UniqueConstraint("cart_id", "listing_id", name="uq_cart_items_cart_listing"),
    )
    op.create_index("ix_cart_items_cart_id", "cart_items", ["cart_id"], unique=False)
    op.create_index("ix_cart_items_listing_id", "cart_items", ["listing_id"], unique=False)

    op.create_table(
        "orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consumer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'pending_simulated_payment'"),
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            server_default=sa.text("'INR'"),
        ),
        sa.Column("subtotal_minor", sa.Integer(), nullable=False),
        sa.Column("total_minor", sa.Integer(), nullable=False),
        sa.Column(
            "delivery_address_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("cancelled_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("subtotal_minor > 0", name="ck_orders_positive_subtotal_minor"),
        sa.CheckConstraint("total_minor > 0", name="ck_orders_positive_total_minor"),
        sa.CheckConstraint("length(currency) = 3", name="ck_orders_valid_currency_code"),
        sa.CheckConstraint(f"status IN {_VALID_ORDER_STATUSES}", name="ck_orders_valid_status"),
        sa.ForeignKeyConstraint(
            ["consumer_id"],
            ["users.id"],
            name="fk_orders_consumer_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_user_id"],
            ["users.id"],
            name="fk_orders_cancelled_by_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_orders"),
        sa.UniqueConstraint(
            "consumer_id",
            "idempotency_key",
            name="uq_orders_consumer_idempotency_key",
        ),
    )
    op.create_index("ix_orders_consumer_id", "orders", ["consumer_id"], unique=False)
    op.create_index("ix_orders_status", "orders", ["status"], unique=False)
    op.create_index(
        "ix_orders_consumer_created",
        "orders",
        ["consumer_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_orders_status_created",
        "orders",
        ["status", "created_at"],
        unique=False,
    )

    op.create_table(
        "order_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("farmer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("listing_title_snapshot", sa.String(length=160), nullable=False),
        sa.Column("product_name_snapshot", sa.String(length=120), nullable=False),
        sa.Column("unit_snapshot", sa.String(length=24), nullable=False),
        sa.Column("unit_price_minor_snapshot", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("line_total_minor", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            server_default=sa.text("'INR'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "unit_price_minor_snapshot > 0",
            name="ck_order_lines_positive_unit_price_minor",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_order_lines_positive_quantity"),
        sa.CheckConstraint("line_total_minor > 0", name="ck_order_lines_positive_line_total_minor"),
        sa.CheckConstraint("length(currency) = 3", name="ck_order_lines_valid_currency_code"),
        sa.CheckConstraint(
            f"unit_snapshot IN {_VALID_UNITS}",
            name="ck_order_lines_valid_unit_snapshot",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_order_lines_order_id_orders",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name="fk_order_lines_listing_id_listings",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["farmer_id"],
            ["users.id"],
            name="fk_order_lines_farmer_id_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_order_lines_product_id_products",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_order_lines"),
    )
    op.create_index("ix_order_lines_order_id", "order_lines", ["order_id"], unique=False)
    op.create_index("ix_order_lines_listing_id", "order_lines", ["listing_id"], unique=False)
    op.create_index("ix_order_lines_farmer_id", "order_lines", ["farmer_id"], unique=False)
    op.create_index("ix_order_lines_product_id", "order_lines", ["product_id"], unique=False)
    op.create_index(
        "ix_order_lines_farmer_created",
        "order_lines",
        ["farmer_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "simulated_payment_intents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("consumer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount_minor", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            server_default=sa.text("'INR'"),
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'simulated_pending'"),
        ),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("receipt_code", sa.String(length=64), nullable=True),
        sa.Column("disclaimer_text", sa.Text(), nullable=False),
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
            "amount_minor > 0",
            name="ck_simulated_payment_intents_positive_amount_minor",
        ),
        sa.CheckConstraint(
            "length(currency) = 3",
            name="ck_simulated_payment_intents_valid_currency_code",
        ),
        sa.CheckConstraint(
            f"status IN {_VALID_PAYMENT_STATUSES}",
            name="ck_simulated_payment_intents_valid_status",
        ),
        sa.CheckConstraint(
            "is_simulated = true",
            name="ck_simulated_payment_intents_must_be_simulated",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_simulated_payment_intents_order_id_orders",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["consumer_id"],
            ["users.id"],
            name="fk_simulated_payment_intents_consumer_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_simulated_payment_intents"),
        sa.UniqueConstraint("order_id", name="uq_simulated_payment_intents_order_id"),
        sa.UniqueConstraint("receipt_code", name="uq_simulated_payment_intents_receipt_code"),
    )
    op.create_index(
        "ix_simulated_payment_intents_order_id",
        "simulated_payment_intents",
        ["order_id"],
        unique=True,
    )
    op.create_index(
        "ix_simulated_payment_intents_consumer_id",
        "simulated_payment_intents",
        ["consumer_id"],
        unique=False,
    )
    op.create_index(
        "ix_simulated_payment_intents_status",
        "simulated_payment_intents",
        ["status"],
        unique=False,
    )

    op.create_table(
        "simulated_payment_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("intent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            f"outcome IN {_VALID_ATTEMPT_OUTCOMES}",
            name="ck_simulated_payment_attempts_valid_outcome",
        ),
        sa.CheckConstraint(
            "is_simulated = true",
            name="ck_simulated_payment_attempts_must_be_simulated",
        ),
        sa.ForeignKeyConstraint(
            ["intent_id"],
            ["simulated_payment_intents.id"],
            name="fk_simulated_payment_attempts_intent_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name="fk_simulated_payment_attempts_actor_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_simulated_payment_attempts"),
    )
    op.create_index(
        "ix_simulated_payment_attempts_intent_id",
        "simulated_payment_attempts",
        ["intent_id"],
        unique=False,
    )

    # Mandatory Supabase RLS defense-in-depth per ADR 0004 (no anon/authenticated policies).
    op.execute("ALTER TABLE public.carts ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.cart_items ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.order_lines ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.simulated_payment_intents ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE public.simulated_payment_attempts ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_index(
        "ix_simulated_payment_attempts_intent_id",
        table_name="simulated_payment_attempts",
    )
    op.drop_table("simulated_payment_attempts")

    op.drop_index("ix_simulated_payment_intents_status", table_name="simulated_payment_intents")
    op.drop_index(
        "ix_simulated_payment_intents_consumer_id",
        table_name="simulated_payment_intents",
    )
    op.drop_index(
        "ix_simulated_payment_intents_order_id",
        table_name="simulated_payment_intents",
    )
    op.drop_table("simulated_payment_intents")

    op.drop_index("ix_order_lines_farmer_created", table_name="order_lines")
    op.drop_index("ix_order_lines_product_id", table_name="order_lines")
    op.drop_index("ix_order_lines_farmer_id", table_name="order_lines")
    op.drop_index("ix_order_lines_listing_id", table_name="order_lines")
    op.drop_index("ix_order_lines_order_id", table_name="order_lines")
    op.drop_table("order_lines")

    op.drop_index("ix_orders_status_created", table_name="orders")
    op.drop_index("ix_orders_consumer_created", table_name="orders")
    op.drop_index("ix_orders_status", table_name="orders")
    op.drop_index("ix_orders_consumer_id", table_name="orders")
    op.drop_table("orders")

    op.drop_index("ix_cart_items_listing_id", table_name="cart_items")
    op.drop_index("ix_cart_items_cart_id", table_name="cart_items")
    op.drop_table("cart_items")

    op.drop_index("ix_carts_consumer_id", table_name="carts")
    op.drop_table("carts")
