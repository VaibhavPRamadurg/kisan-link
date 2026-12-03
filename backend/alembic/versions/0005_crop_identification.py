"""crop identification requests table with Supabase RLS

Revision ID: 0005_crop_identification
Revises: 0004_price_intelligence
Create Date: 2026-12-03 23:09:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_crop_identification"
down_revision: str | None = "0004_price_intelligence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_VALID_STATUSES = "('pending', 'completed_demo', 'unavailable', 'failed')"
_VALID_MIME = "('image/jpeg', 'image/png', 'image/webp')"


def upgrade() -> None:
    op.create_table(
        "crop_identification_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=120), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hex", sa.String(length=64), nullable=False),
        sa.Column("consent_accepted", sa.Boolean(), nullable=False),
        sa.Column(
            "processing_status",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("is_fallback", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("provider_name", sa.String(length=80), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("predicted_crop_label", sa.String(length=120), nullable=True),
        sa.Column("confidence_score", sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column("disclaimer_text", sa.Text(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "raw_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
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
        sa.CheckConstraint(
            "file_size_bytes > 0",
            name="ck_crop_identification_requests_positive_file_size_bytes",
        ),
        sa.CheckConstraint(
            "length(sha256_hex) = 64",
            name="ck_crop_identification_requests_valid_sha256_hex",
        ),
        sa.CheckConstraint(
            f"content_type IN {_VALID_MIME}",
            name="ck_crop_identification_requests_valid_content_type",
        ),
        sa.CheckConstraint(
            f"processing_status IN {_VALID_STATUSES}",
            name="ck_crop_identification_requests_valid_processing_status",
        ),
        sa.CheckConstraint(
            "consent_accepted = true",
            name="ck_crop_identification_requests_consent_must_be_accepted",
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="ck_crop_identification_requests_valid_confidence_score",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_crop_identification_requests_user_id_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_crop_identification_requests"),
        sa.UniqueConstraint("storage_key", name="uq_crop_identification_requests_storage_key"),
    )
    op.create_index(
        "ix_crop_identification_requests_user_id",
        "crop_identification_requests",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_crop_identification_requests_processing_status",
        "crop_identification_requests",
        ["processing_status"],
        unique=False,
    )
    op.create_index(
        "ix_crop_id_requests_user_created",
        "crop_identification_requests",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_crop_id_requests_status_created",
        "crop_identification_requests",
        ["processing_status", "created_at"],
        unique=False,
    )

    # Mandatory Supabase RLS defense-in-depth per ADR 0004 (no anon/authenticated policies).
    op.execute("ALTER TABLE public.crop_identification_requests ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    op.drop_index(
        "ix_crop_id_requests_status_created",
        table_name="crop_identification_requests",
    )
    op.drop_index(
        "ix_crop_id_requests_user_created",
        table_name="crop_identification_requests",
    )
    op.drop_index(
        "ix_crop_identification_requests_processing_status",
        table_name="crop_identification_requests",
    )
    op.drop_index(
        "ix_crop_identification_requests_user_id",
        table_name="crop_identification_requests",
    )
    op.drop_table("crop_identification_requests")
