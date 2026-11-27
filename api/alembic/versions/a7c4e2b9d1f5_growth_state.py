"""growth plan state

Revision ID: a7c4e2b9d1f5
Revises: f3b8d2e6a1c4
Create Date: 2026-11-27 23:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a7c4e2b9d1f5"
down_revision: str | Sequence[str] | None = "f3b8d2e6a1c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "growth_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("growth_state")
