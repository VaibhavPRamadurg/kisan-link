"""Establish the empty Alembic baseline.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-02

No application tables are created here. The first domain schema arrives in Phase 1.
Downgrade of this revision removes nothing except leaving Alembic's version table
for Alembic itself to manage.
"""

from collections.abc import Sequence

revision: str = "0001_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
