"""business profile and user plan adjustments

Revision ID: b7c1e4a2f9d0
Revises: d525d44b8800
Create Date: 2026-11-27 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7c1e4a2f9d0"
down_revision: str | Sequence[str] | None = "d525d44b8800"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plan_adjustments",
        sa.Column("source", sa.String(length=16), nullable=False, server_default="agent"),
    )
    op.add_column(
        "plan_adjustments", sa.Column("note", sa.Text(), nullable=False, server_default="")
    )
    op.create_table(
        "business_profile",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("owner_name", sa.String(length=120), nullable=False),
        sa.Column("sector", sa.String(length=64), nullable=False),
        sa.Column("city", sa.String(length=64), nullable=False),
        sa.Column("vat_number", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=False),
        sa.Column("language", sa.String(length=2), nullable=False),
        sa.Column("cash_buffer_cents", sa.BigInteger(), nullable=False),
        sa.Column("brief_enabled", sa.Boolean(), nullable=False),
        sa.Column("brief_weekday", sa.Integer(), nullable=False),
        sa.Column("alert_shortfall", sa.Boolean(), nullable=False),
        sa.Column("alert_overdue", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("business_profile")
    op.drop_column("plan_adjustments", "note")
    op.drop_column("plan_adjustments", "source")
