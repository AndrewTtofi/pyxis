"""offers state and account type

Revision ID: f3b8d2e6a1c4
Revises: e4f2a9c1d7b3
Create Date: 2026-11-27 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f3b8d2e6a1c4"
down_revision: str | Sequence[str] | None = "e4f2a9c1d7b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "offers_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column(
        "business_profile",
        sa.Column("account_type", sa.String(length=16), nullable=False, server_default="both"),
    )


def downgrade() -> None:
    op.drop_column("business_profile", "account_type")
    op.drop_table("offers_state")
