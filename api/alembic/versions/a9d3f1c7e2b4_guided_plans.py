"""guided plans (app/plans_guided: step-by-step checklists after an accepted recommendation)

Revision ID: a9d3f1c7e2b4
Revises: f7a1c3e5b9d2
Create Date: 2026-11-28 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9d3f1c7e2b4"
down_revision: str | Sequence[str] | None = "f7a1c3e5b9d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "guided_plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("workspace", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("dedupe_key", sa.String(length=128), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_guided_plans_workspace", "guided_plans", ["workspace"])
    op.create_index("ix_guided_plans_status", "guided_plans", ["status"])
    op.create_index("ix_guided_plans_dedupe_key", "guided_plans", ["dedupe_key"])


def downgrade() -> None:
    op.drop_index("ix_guided_plans_dedupe_key", table_name="guided_plans")
    op.drop_index("ix_guided_plans_status", table_name="guided_plans")
    op.drop_index("ix_guided_plans_workspace", table_name="guided_plans")
    op.drop_table("guided_plans")
