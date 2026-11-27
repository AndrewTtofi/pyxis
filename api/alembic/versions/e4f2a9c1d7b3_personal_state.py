"""personal finance state

Revision ID: e4f2a9c1d7b3
Revises: b7c1e4a2f9d0
Create Date: 2026-11-27 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e4f2a9c1d7b3"
down_revision: str | Sequence[str] | None = "b7c1e4a2f9d0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "personal_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("personal_state")
