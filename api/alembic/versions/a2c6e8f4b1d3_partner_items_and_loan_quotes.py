"""partner queue (app/partner) and smart-loan quotes (app/loans)

Revision ID: a2c6e8f4b1d3
Revises: e9a3c7f2b6d4
Create Date: 2026-11-28 02:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a2c6e8f4b1d3"
down_revision: str | Sequence[str] | None = "e9a3c7f2b6d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "partner_item",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("partner", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("ref", sa.String(32), nullable=False, unique=True),
        sa.Column("workspace", sa.String(16), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("decision", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_partner_item_partner", "partner_item", ["partner"])
    op.create_index("ix_partner_item_kind", "partner_item", ["kind"])
    op.create_index("ix_partner_item_status", "partner_item", ["status"])
    op.create_table(
        "loan_quote",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("workspace", sa.String(16), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("loan_quote")
    op.drop_index("ix_partner_item_status", table_name="partner_item")
    op.drop_index("ix_partner_item_kind", table_name="partner_item")
    op.drop_index("ix_partner_item_partner", table_name="partner_item")
    op.drop_table("partner_item")
