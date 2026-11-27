"""ORM models. Import every model here so Alembic autogenerate can see it.

Single-tenant for the hackathon: one business per deployment.
"""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    DDL,
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class BankConnection(Base):
    """A consent (BoC subscription) linking the business's bank accounts."""

    __tablename__ = "bank_connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), default="boc")
    subscription_id: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[str] = mapped_column(String(32))  # ConsentStatus values
    # OAuth `state` for the consent redirect (CSRF protection); cleared once used.
    oauth_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    account_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AuditLog(Base):
    """Append-only record of every action taken by a user, an agent or the system."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    actor: Mapped[str] = mapped_column(String(64))  # "user", "agent:payments", "system"
    action: Mapped[str] = mapped_column(String(64))  # e.g. "bank.consent.created"
    entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Proposal(Base):
    """An action an agent proposes. Nothing executes until the user approves it."""

    __tablename__ = "proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent: Mapped[str] = mapped_column(
        String(32)
    )  # collections | payments | compliance | financing
    kind: Mapped[str] = mapped_column(String(64))  # e.g. "collections.reminder"
    status: Mapped[str] = mapped_column(String(16), default="proposed", index=True)
    title: Mapped[str] = mapped_column(Text)
    title_el: Mapped[str] = mapped_column(Text, default="")
    rationale: Mapped[str] = mapped_column(Text, default="")
    rationale_el: Mapped[str] = mapped_column(Text, default="")
    impact_cents: Mapped[int] = mapped_column(BigInteger, default=0)  # effect on the lowest balance
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    dedupe_key: Mapped[str] = mapped_column(String(128), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PlanAdjustment(Base):
    """A change to the cash plan created by an executed proposal; the forecast applies these."""

    __tablename__ = "plan_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(
        String(32)
    )  # bill_date | collection | financing | vat_reserve
    ref_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    on_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount_cents: Mapped[int] = mapped_column(BigInteger, default=0)
    label: Mapped[str] = mapped_column(Text, default="")
    # "agent" (an executed proposal) or "user" (a what-if entered on the cash flow page)
    source: Mapped[str] = mapped_column(String(16), default="agent", server_default="agent")
    note: Mapped[str] = mapped_column(Text, default="", server_default="")
    proposal_id: Mapped[int | None] = mapped_column(ForeignKey("proposals.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BusinessProfile(Base):
    """The business's profile and preferences (single row: one business per deployment)."""

    __tablename__ = "business_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    owner_name: Mapped[str] = mapped_column(String(120), default="")
    sector: Mapped[str] = mapped_column(String(64), default="bakery")
    city: Mapped[str] = mapped_column(String(64), default="Nicosia")
    vat_number: Mapped[str] = mapped_column(String(32), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    language: Mapped[str] = mapped_column(String(2), default="en")
    # Safety floor: the owner wants at least this much cash at all times (cents)
    cash_buffer_cents: Mapped[int] = mapped_column(BigInteger, default=0)
    brief_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    brief_weekday: Mapped[int] = mapped_column(Integer, default=0)  # 0 = Monday
    alert_shortfall: Mapped[bool] = mapped_column(Boolean, default=True)
    alert_overdue: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


# The audit log is append-only at the database level. Only the demo reset may delete, by setting
# the session flag `tameio.allow_audit_delete = 'on'` inside its transaction.
AUDIT_APPEND_ONLY_SQL = """
CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' AND current_setting('tameio.allow_audit_delete', true) = 'on' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION 'audit_log is append-only';
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS audit_log_append_only ON audit_log;
CREATE TRIGGER audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION audit_log_append_only();
"""
event.listen(
    AuditLog.__table__,
    "after_create",
    DDL(AUDIT_APPEND_ONLY_SQL).execute_if(dialect="postgresql"),
)
