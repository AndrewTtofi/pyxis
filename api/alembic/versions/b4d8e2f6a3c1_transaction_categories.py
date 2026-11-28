"""transaction categories the owner chose (one transaction, or always for a counterparty)

Revision ID: b4d8e2f6a3c1
Revises: a9d3f1c7e2b4
Create Date: 2026-11-28 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b4d8e2f6a3c1"
down_revision: str | Sequence[str] | None = "a9d3f1c7e2b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "transaction_category",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace", sa.String(length=16), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("key", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace", "scope", "key", name="uq_transaction_category"),
    )
    op.create_index("ix_transaction_category_workspace", "transaction_category", ["workspace"])


def downgrade() -> None:
    op.drop_index("ix_transaction_category_workspace", table_name="transaction_category")
    op.drop_table("transaction_category")
