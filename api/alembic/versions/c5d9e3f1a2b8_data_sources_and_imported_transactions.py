"""data sources per workspace and imported statement transactions

Revision ID: c5d9e3f1a2b8
Revises: a7c4e2b9d1f5
Create Date: 2026-11-27 23:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c5d9e3f1a2b8"
down_revision: str | Sequence[str] | None = "a7c4e2b9d1f5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "data_source_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "imported_transaction",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("workspace", sa.String(16), nullable=False),
        sa.Column("account", sa.String(64), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("balance_cents", sa.BigInteger(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("counterparty", sa.String(200), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_imported_transaction_workspace", "imported_transaction", ["workspace"])
    op.create_index("ix_imported_transaction_date", "imported_transaction", ["date"])


def downgrade() -> None:
    op.drop_index("ix_imported_transaction_date", table_name="imported_transaction")
    op.drop_index("ix_imported_transaction_workspace", table_name="imported_transaction")
    op.drop_table("imported_transaction")
    op.drop_table("data_source_state")
