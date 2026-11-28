"""Invoices and bills: who owes the business, and whom the business owes.

Reads Jinius (customer invoices, supplier bills, marketplace sales) and overlays Pyxis's plan:
active plan adjustments (reminders sent, bills paid in a batch, bills moved) and agent proposals
that are still waiting for approval. Read-only: approvals stay in the plan.

Expected payment dates reuse the forecast engine (`receivable_events` with the active plan), so
this page always agrees with the cash-flow forecast.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.forecast.engine import Adjustments, customer_delays, receivable_events
from app.forecast.service import apply_adjustment
from app.integrations.factory import get_jinius_client
from app.integrations.jinius.base import (
    Bill,
    Invoice,
    InvoiceStatus,
    JiniusClient,
    JiniusUnavailable,
)
from app.models import PlanAdjustment, Proposal

router = APIRouter(prefix="/ledger", tags=["ledger"])

DbDep = Annotated[Session, Depends(get_db)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]

HISTORY_PER_CUSTOMER = 6
SALES_WINDOW_DAYS = 30

InvoiceState = Literal["open", "overdue", "reminder_sent", "expected"]
BillState = Literal["due", "overdue", "scheduled", "moved"]
ReceivableBucket = Literal["not_due", "d1_30", "d31_60", "d60_plus"]
PayableBucket = Literal["overdue", "due_7", "due_30", "later"]


class ProposalRef(BaseModel):
    id: int
    kind: str
    status: str
    title: str
    title_el: str


class Bucket(BaseModel):
    key: str
    amount_cents: int
    count: int


class InvoiceItem(BaseModel):
    invoice_id: str
    number: str
    customer_id: str | None
    customer_name: str
    issue_date: date
    due_date: date
    amount_cents: int
    state: InvoiceState
    days_overdue: int
    # When Pyxis expects the money (forecast engine, active plan). None = at risk, not counted.
    expected_date: date | None
    reminder_sent_on: date | None
    pending_proposal: ProposalRef | None
    # J1: sent through Jinius e-invoicing (a public customer); "public" | "private" | None
    customer_type: str | None = None
    einvoice_sent_on: date | None = None


class BillItem(BaseModel):
    bill_id: str
    supplier_id: str
    supplier_name: str
    description: str
    due_date: date
    latest_date: date
    amount_cents: int
    state: BillState
    days_overdue: int
    pay_date: date  # when the money leaves under the active plan
    pending_proposal: ProposalRef | None


class PaidInvoice(BaseModel):
    number: str
    issue_date: date
    due_date: date
    paid_date: date
    amount_cents: int
    days_late: int


class Customer(BaseModel):
    customer_id: str
    name: str
    email: str | None
    # Median days past the due date over paid invoices (same estimate the forecast uses).
    usual_delay_days: int | None
    paid_count: int
    on_time_count: int
    open_cents: int
    history: list[PaidInvoice]


class ReceivablesOut(BaseModel):
    total_cents: int
    overdue_cents: int
    expected_30d_cents: int
    at_risk_cents: int
    count: int
    ageing: list[Bucket]
    items: list[InvoiceItem]
    customers: list[Customer]


class PayablesOut(BaseModel):
    total_cents: int
    due_14d_cents: int
    scheduled_cents: int
    count: int
    ageing: list[Bucket]
    items: list[BillItem]


class SalesOut(BaseModel):
    days: int
    total_cents: int
    count: int


class LedgerOut(BaseModel):
    today: date
    source: Literal["demo", "jinius"]
    receivables: ReceivablesOut
    payables: PayablesOut
    sales: SalesOut


def _plan(db: Session) -> tuple[Adjustments, dict[str, PlanAdjustment]]:
    """Active plan adjustments as the engine sees them, plus the collection rows by invoice."""
    adj = Adjustments()
    collections: dict[str, PlanAdjustment] = {}
    rows = db.scalars(
        select(PlanAdjustment)
        .where(PlanAdjustment.active.is_(True))
        .order_by(PlanAdjustment.created_at)
    ).all()
    for row in rows:
        apply_adjustment(adj, row.kind, row.ref_id, row.on_date, row.amount_cents, row.label)
        # Prefer the agent's row (the reminder really went out) over a later what-if.
        if row.kind == "collection" and row.ref_id:
            if (
                row.source == "agent"
                or collections.get(row.ref_id) is None
                or collections[row.ref_id].source != "agent"
            ):
                collections[row.ref_id] = row
    return adj, collections


def _pending(db: Session) -> tuple[dict[str, ProposalRef], dict[str, ProposalRef]]:
    """Proposals awaiting approval, keyed by the invoice or bill they act on."""
    by_invoice: dict[str, ProposalRef] = {}
    by_bill: dict[str, ProposalRef] = {}
    rows = db.scalars(
        select(Proposal).where(Proposal.status == "proposed").order_by(Proposal.id)
    ).all()
    for p in rows:
        ref = ProposalRef(id=p.id, kind=p.kind, status=p.status, title=p.title, title_el=p.title_el)
        payload = p.payload or {}
        if p.kind == "collections.reminder" and payload.get("invoice_id"):
            by_invoice[payload["invoice_id"]] = ref
        elif p.kind == "payments.reschedule" and payload.get("bill_id"):
            by_bill[payload["bill_id"]] = ref
        elif p.kind == "payments.batch":
            for item in payload.get("payments", []):
                # A reschedule of the same bill is the more specific suggestion; keep it.
                by_bill.setdefault(item.get("bill_id", ""), ref)
    return by_invoice, by_bill


def _einvoice(plan: PlanAdjustment | None) -> bool:
    """The collection row an approved Jinius e-invoice (J1) adds, not a reminder."""
    return plan is not None and plan.source == "agent" and plan.label.endswith("(Jinius e-invoice)")


def _receivable_bucket(days_overdue: int) -> ReceivableBucket:
    if days_overdue <= 0:
        return "not_due"
    if days_overdue <= 30:
        return "d1_30"
    if days_overdue <= 60:
        return "d31_60"
    return "d60_plus"


def _payable_bucket(today: date, pay_date: date) -> PayableBucket:
    days = (pay_date - today).days
    if days < 0:
        return "overdue"
    if days <= 7:
        return "due_7"
    if days <= 30:
        return "due_30"
    return "later"


def _buckets(keys: tuple[str, ...], pairs: list[tuple[str, int]]) -> list[Bucket]:
    amounts: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for key, cents in pairs:
        amounts[key] += cents
        counts[key] += 1
    return [Bucket(key=k, amount_cents=amounts[k], count=counts[k]) for k in keys]


def build_receivables(
    invoices: list[Invoice],
    today: date,
    adj: Adjustments,
    collections: dict[str, PlanAdjustment],
    pending: dict[str, ProposalRef],
) -> ReceivablesOut:
    # Same events the forecast uses, over a long horizon so every open invoice gets a date.
    events, at_risk = receivable_events(invoices, today, today + timedelta(days=3650), adj)
    expected = {e.source.removeprefix("invoice:"): e.date for e in events}

    items: list[InvoiceItem] = []
    for inv in invoices:
        if inv.status not in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE):
            continue
        days_overdue = max(0, (today - inv.due_date).days)
        plan = collections.get(inv.invoice_id)
        state: InvoiceState
        if inv.status == InvoiceStatus.OPEN and days_overdue == 0:
            state = "open"
        elif plan is not None:
            state = (
                "reminder_sent" if plan.source == "agent" and not _einvoice(plan) else "expected"
            )
        else:
            state = "overdue"
        items.append(
            InvoiceItem(
                invoice_id=inv.invoice_id,
                number=inv.number,
                customer_id=inv.customer_id,
                customer_name=inv.customer_name,
                issue_date=inv.issue_date,
                due_date=inv.due_date,
                amount_cents=inv.amount_cents,
                state=state,
                days_overdue=days_overdue,
                expected_date=expected.get(inv.invoice_id),
                reminder_sent_on=(
                    plan.created_at.date()
                    if plan is not None and plan.source == "agent" and not _einvoice(plan)
                    else None
                ),
                customer_type=inv.customer_type,
                einvoice_sent_on=plan.created_at.date() if _einvoice(plan) else None,
                pending_proposal=pending.get(inv.invoice_id) if state == "overdue" else None,
            )
        )
    # Most urgent first: longest overdue, then soonest due.
    items.sort(key=lambda i: (-i.days_overdue, i.due_date))

    horizon = today + timedelta(days=30)
    return ReceivablesOut(
        total_cents=sum(i.amount_cents for i in items),
        overdue_cents=sum(i.amount_cents for i in items if i.days_overdue > 0),
        expected_30d_cents=sum(
            i.amount_cents for i in items if i.expected_date and i.expected_date <= horizon
        ),
        at_risk_cents=at_risk,
        count=len(items),
        ageing=_buckets(
            ("not_due", "d1_30", "d31_60", "d60_plus"),
            [(_receivable_bucket(i.days_overdue), i.amount_cents) for i in items],
        ),
        items=items,
        customers=build_customers(invoices, items),
    )


def build_customers(invoices: list[Invoice], items: list[InvoiceItem]) -> list[Customer]:
    delays = customer_delays(invoices)
    paid: dict[str, list[Invoice]] = defaultdict(list)
    names: dict[str, tuple[str, str | None]] = {}
    for inv in invoices:
        if not inv.customer_id:
            continue
        names.setdefault(inv.customer_id, (inv.customer_name, inv.customer_email))
        if inv.status == InvoiceStatus.PAID and inv.paid_date:
            paid[inv.customer_id].append(inv)
    open_by: dict[str, int] = defaultdict(int)
    for item in items:
        if item.customer_id:
            open_by[item.customer_id] += item.amount_cents

    customers = []
    for cid, (name, email) in names.items():
        history = sorted(paid[cid], key=lambda i: i.paid_date or i.due_date, reverse=True)
        late = [((i.paid_date or i.due_date) - i.due_date).days for i in history]
        customers.append(
            Customer(
                customer_id=cid,
                name=name,
                email=email,
                usual_delay_days=delays.get(cid),
                paid_count=len(history),
                on_time_count=sum(1 for d in late if d <= 0),
                open_cents=open_by[cid],
                history=[
                    PaidInvoice(
                        number=i.number,
                        issue_date=i.issue_date,
                        due_date=i.due_date,
                        paid_date=i.paid_date or i.due_date,
                        amount_cents=i.amount_cents,
                        days_late=max(0, d),
                    )
                    for i, d in zip(history[:HISTORY_PER_CUSTOMER], late, strict=False)
                ],
            )
        )
    customers.sort(key=lambda c: (-c.open_cents, c.name))
    return customers


def build_payables(
    bills: list[Bill], today: date, adj: Adjustments, pending: dict[str, ProposalRef]
) -> PayablesOut:
    items: list[BillItem] = []
    for b in bills:
        moved = adj.bill_dates.get(b.bill_id)
        pay_date = moved or b.due_date
        state: BillState
        if b.bill_id in adj.paid_bills:
            state = "scheduled"
        elif moved is not None:
            state = "moved"
        elif b.due_date < today:
            state = "overdue"
        else:
            state = "due"
        items.append(
            BillItem(
                bill_id=b.bill_id,
                supplier_id=b.supplier_id,
                supplier_name=b.supplier_name,
                description=b.description,
                due_date=b.due_date,
                latest_date=b.latest_date,
                amount_cents=b.amount_cents,
                state=state,
                days_overdue=max(0, (today - pay_date).days) if state == "overdue" else 0,
                pay_date=pay_date,
                pending_proposal=pending.get(b.bill_id) if state in ("due", "overdue") else None,
            )
        )
    items.sort(key=lambda i: (i.pay_date, i.supplier_name))
    horizon = today + timedelta(days=14)
    return PayablesOut(
        total_cents=sum(i.amount_cents for i in items),
        due_14d_cents=sum(i.amount_cents for i in items if i.pay_date <= horizon),
        scheduled_cents=sum(i.amount_cents for i in items if i.state == "scheduled"),
        count=len(items),
        ageing=_buckets(
            ("overdue", "due_7", "due_30", "later"),
            [(_payable_bucket(today, i.pay_date), i.amount_cents) for i in items],
        ),
        items=items,
    )


@router.get("", response_model=LedgerOut)
async def get_ledger(db: DbDep, jinius: JiniusDep) -> LedgerOut:
    settings = get_settings()
    today = settings.today()
    try:
        invoices = await jinius.list_invoices()
        bills = await jinius.list_bills()
        sales = await jinius.list_sales(today - timedelta(days=SALES_WINDOW_DAYS), today)
    except (NotImplementedError, JiniusUnavailable) as e:
        raise HTTPException(status_code=503, detail="Jinius is not available right now") from e

    adj, collections = _plan(db)
    pending_invoices, pending_bills = _pending(db)
    return LedgerOut(
        today=today,
        source="demo" if settings.demo_story else "jinius",
        receivables=build_receivables(invoices, today, adj, collections, pending_invoices),
        payables=build_payables(bills, today, adj, pending_bills),
        sales=SalesOut(
            days=SALES_WINDOW_DAYS,
            total_cents=sum(s.amount_cents for s in sales),
            count=len(sales),
        ),
    )
