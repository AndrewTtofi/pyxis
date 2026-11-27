"""inventory state (equipment, stock and decisions on upcoming needs)

Revision ID: c8d4f2a6e1b9
Revises: a2c6e8f4b1d3
Create Date: 2026-11-28 03:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c8d4f2a6e1b9"
down_revision: str | Sequence[str] | None = "a2c6e8f4b1d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inventory_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("inventory_state")
