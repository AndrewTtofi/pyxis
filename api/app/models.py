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
    UniqueConstraint,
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
    # What the owner manages here: "business", "personal" or "both" (the demo default).
    account_type: Mapped[str] = mapped_column(String(16), default="both", server_default="both")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class PersonalState(Base):
    """The owner's personal-finance choices (single row): decided suggestions, goals, moves,
    holdings and the invest profile, as one JSON document. The demo data itself is generated
    (`app/personal/scenario.py`); this row holds only what the user changed."""

    __tablename__ = "personal_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class OffersState(Base):
    """Cost-cut decisions (single row): which supplier switches were requested (a quote request
    through Jinius Tenders) or dismissed, as one JSON document. Offers themselves come from the
    offers provider; this row holds only what the user decided."""

    __tablename__ = "offers_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class GrowthState(Base):
    """The growth-plan application (single row), as one JSON document: which levers, the figures
    the owner saw, and its status. It never touches the forecast, the plan or the bridge offer."""

    __tablename__ = "growth_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class JiniusState(Base):
    """Jinius network features, one JSON document per row. Row 1 is the mock Jinius gateway's own
    state (invitations, tenders, shop: what the real Jinius would store; MOCK_MODE only). Row 2 is
    Pyxis's side (dismissed invitations, the buying context of each tender)."""

    __tablename__ = "jinius_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class DataSourceState(Base):
    """Where each workspace's data comes from (single row), as one JSON document:
    `{"business": {"source": "demo" | "boc" | "import", ...}, "personal": {...}}`.
    See docs/own-data.md. No key for a workspace means its default (demo in MOCK_MODE)."""

    __tablename__ = "data_source_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class ImportedTransaction(Base):
    """One transaction from an uploaded Bank of Cyprus statement (CSV or OFX)."""

    __tablename__ = "imported_transaction"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    workspace: Mapped[str] = mapped_column(String(16), index=True)  # business | personal
    account: Mapped[str] = mapped_column(String(64))
    seq: Mapped[int] = mapped_column(Integer, default=0)  # order within the file
    on_date: Mapped[date] = mapped_column("date", Date, index=True)
    amount_cents: Mapped[int] = mapped_column(BigInteger)  # signed: negative = money out
    balance_cents: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    description: Mapped[str] = mapped_column(Text, default="")
    counterparty: Mapped[str] = mapped_column(String(200), default="")
    category: Mapped[str] = mapped_column(String(32), default="other")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class JccOrder(Base):
    """A JCC card-payment order as the business sees it (both gateway modes): a pay link in a
    collection reminder (kind "invoice") or a payment at the counter QR (kind "counter").
    `status` changes only after Pyxis re-checks the gateway (getOrderStatusExtended.do)."""

    __tablename__ = "jcc_order"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), unique=True)  # JCC's mdOrder
    order_number: Mapped[str] = mapped_column(String(32), unique=True)  # ours, unique per merchant
    kind: Mapped[str] = mapped_column(String(16), default="invoice")  # invoice | counter
    invoice_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    invoice_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    customer: Mapped[str] = mapped_column(String(200), default="")
    amount_cents: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    language: Mapped[str] = mapped_column(String(2), default="en")
    form_url: Mapped[str] = mapped_column(Text, default="")
    # registered | paid | declined | refunded | reversed
    status: Mapped[str] = mapped_column(String(16), default="registered", index=True)
    method: Mapped[str | None] = mapped_column(String(16), nullable=True)  # card | apple_pay | ...
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # business date
    refunded_cents: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class JccState(Base):
    """JCC settings and the mock gateway (single row), as one JSON document:
    `{"counter_link": "<id>", "mock_orders": {orderId: {...JCC-side order...}}}`. The mock
    keeps the gateway's side of each order here, so it survives restarts like the real one."""

    __tablename__ = "jcc_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class PartnerItem(Base):
    """A record in a partner's queue (app/partner, docs/partner-api.md): a loan application for
    Bank of Cyprus, an opportunity or an order for Jinius. `data` holds only what the customer
    consented to share; `decision` holds the partner's answer. Each partner key sees only rows
    with its own `partner`."""

    __tablename__ = "partner_item"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner: Mapped[str] = mapped_column(String(16), index=True)  # boc | jinius
    kind: Mapped[str] = mapped_column(String(32), index=True)  # loan_application, opportunity
    ref: Mapped[str] = mapped_column(String(32), unique=True)  # public reference, e.g. BOC-LOA-0001
    workspace: Mapped[str] = mapped_column(String(16), default="business")  # business | personal
    status: Mapped[str] = mapped_column(String(24), default="submitted", index=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    decision: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class LoanQuote(Base):
    """A smart-loan quote (app/loans): affordability verdict, Bank of Cyprus options and the risk
    grade the customer saw. Nothing is shared with the bank until an application is made."""

    __tablename__ = "loan_quote"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace: Mapped[str] = mapped_column(String(16), default="business")
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InventoryState(Base):
    """Business inventory (single row), as one JSON document: equipment and assets, stock items,
    and what the owner did about each upcoming need (app/inventory). No row means the demo
    bakery's seeded inventory; the row is written on the first change."""

    __tablename__ = "inventory_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class StaffState(Base):
    """Staff get Pyxis free (single row), as one JSON document: the owner's consent, each staff
    member's invitation (name and the phone or email the owner typed; never salaries) and, once
    they join, whether they opened a Bank of Cyprus salary account (app/staff)."""

    __tablename__ = "staff_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class GuidedPlan(Base):
    """A guided plan (app/plans_guided): a short numbered checklist Pyxis made after the owner
    accepted a recommendation (e.g. "finance the oven and hire a baker"). Steps live in `data`
    (JSON) and unlock in order; completing one is audited."""

    __tablename__ = "guided_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))  # e.g. "funding.finance_and_hire"
    workspace: Mapped[str] = mapped_column(String(16), default="business", index=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    dedupe_key: Mapped[str] = mapped_column(String(128), index=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class TransactionCategory(Base):
    """A category the owner chose on "All transactions" (app/routers/transactions.py).

    `scope` "transaction": one transaction (`key` = its id); "counterparty": a rule, "always for
    this counterparty" (`key` = the normalised counterparty). Only the transactions list, its
    summary and the CSV export use these; the forecast and the budgets keep Pyxis's own sorting.
    """

    __tablename__ = "transaction_category"
    __table_args__ = (
        UniqueConstraint("workspace", "scope", "key", name="uq_transaction_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace: Mapped[str] = mapped_column(String(16), index=True)  # business | personal
    scope: Mapped[str] = mapped_column(String(16))  # transaction | counterparty
    key: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(200), default="")  # what the owner saw
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


# The audit log is append-only at the database level. Only the demo reset may delete, by setting
# the session flag `pyxis.allow_audit_delete = 'on'` inside its transaction.
AUDIT_APPEND_ONLY_SQL = """
CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' AND current_setting('pyxis.allow_audit_delete', true) = 'on' THEN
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
