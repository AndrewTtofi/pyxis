"""Rename the audit-delete session setting to the product's name (pyxis.allow_audit_delete).

Revision ID: d8f1a6c3e5b2
Revises: c5d9e3f1a2b8
Create Date: 2026-11-27
"""

from alembic import op

revision = "d8f1a6c3e5b2"
down_revision = "c5d9e3f1a2b8"
branch_labels = None
depends_on = None

_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' AND current_setting('{setting}', true) = 'on' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION 'audit_log is append-only';
END;
$$ LANGUAGE plpgsql;
"""


def upgrade() -> None:
    op.execute(_FUNCTION.format(setting="pyxis.allow_audit_delete"))


def downgrade() -> None:
    op.execute(_FUNCTION.format(setting="tameio.allow_audit_delete"))
