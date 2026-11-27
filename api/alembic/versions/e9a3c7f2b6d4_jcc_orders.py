"""jcc orders and state (mock JCC gateway, pay links, counter QR)

Revision ID: e9a3c7f2b6d4
Revises: b3e7d1c9a4f2
Create Date: 2026-11-28 01:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e9a3c7f2b6d4"
down_revision: str | Sequence[str] | None = "b3e7d1c9a4f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "jcc_order",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.String(64), nullable=False, unique=True),
        sa.Column("order_number", sa.String(32), nullable=False, unique=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("invoice_id", sa.String(128), nullable=True),
        sa.Column("invoice_number", sa.String(64), nullable=True),
        sa.Column("customer", sa.String(200), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("form_url", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("method", sa.String(16), nullable=True),
        sa.Column("paid_on", sa.Date(), nullable=True),
        sa.Column("refunded_cents", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_jcc_order_invoice_id", "jcc_order", ["invoice_id"])
    op.create_index("ix_jcc_order_status", "jcc_order", ["status"])
    op.create_table(
        "jcc_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("jcc_state")
    op.drop_index("ix_jcc_order_status", table_name="jcc_order")
    op.drop_index("ix_jcc_order_invoice_id", table_name="jcc_order")
    op.drop_table("jcc_order")
