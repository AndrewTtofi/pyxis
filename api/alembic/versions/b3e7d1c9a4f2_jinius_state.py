"""jinius state (mock Jinius gateway + the app's own Jinius decisions)

Revision ID: b3e7d1c9a4f2
Revises: d8f1a6c3e5b2
Create Date: 2026-11-27 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b3e7d1c9a4f2"
down_revision: str | Sequence[str] | None = "d8f1a6c3e5b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "jinius_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("jinius_state")
