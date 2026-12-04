"""allow completed_ai status on crop_identification_requests

Revision ID: 0009_crop_id_completed_ai
Revises: 0008_notifications
Create Date: 2026-12-05 00:04:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009_crop_id_completed_ai"
down_revision: str | None = "0008_notifications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_STATUSES = "('pending', 'completed_demo', 'unavailable', 'failed')"
_NEW_STATUSES = "('pending', 'completed_demo', 'completed_ai', 'unavailable', 'failed')"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE crop_identification_requests "
        "DROP CONSTRAINT IF EXISTS ck_crop_identification_requests_valid_processing_status;"
    )
    op.execute(
        "ALTER TABLE crop_identification_requests "
        "ADD CONSTRAINT ck_crop_identification_requests_valid_processing_status "
        f"CHECK (processing_status IN {_NEW_STATUSES});"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE crop_identification_requests "
        "DROP CONSTRAINT IF EXISTS ck_crop_identification_requests_valid_processing_status;"
    )
    op.execute(
        "ALTER TABLE crop_identification_requests "
        "ADD CONSTRAINT ck_crop_identification_requests_valid_processing_status "
        f"CHECK (processing_status IN {_OLD_STATUSES});"
    )
