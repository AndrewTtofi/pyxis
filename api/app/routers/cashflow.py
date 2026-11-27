"""Cash flow page: the full 90-day plan, week by week and item by item, plus owner what-ifs.

What-ifs are `PlanAdjustment` rows with source="user". The forecast applies them everywhere
(this page, the overview, the agents), and every change is written to the audit log.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.agents.text import day, eur
from app.db import get_db
from app.forecast import service
from app.forecast.engine import HORIZON_DAYS, Event, Forecast
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import Bill, Invoice, InvoiceStatus, JiniusClient
from app.models import PlanAdjustment
from app.routers.bank import _bank_error, active_connection

MAX_WHAT_IFS = 50  # what-ifs are re-applied on every forecast run

router = APIRouter(prefix="/cashflow", tags=["cashflow"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]

Origin = Literal["sales_model", "recurring", "invoice", "bill", "vat", "rule", "plan", "what_if"]
WhatIfKind = Literal["collection", "bill_date", "one_off"]
MAX_ONE_OFF_CENTS = 10_000_000_00  # €10m: anything bigger is a typo


# ---- Response models -----------------------------------------------------------------
class CashflowSummary(BaseModel):
    today: date
    horizon_end: date
    opening_balance_cents: int
    total_in_cents: int
    total_out_cents: int
    closing_balance_cents: int
    lowest_balance_cents: int
    lowest_date: date
    first_negative_date: date | None
    gap_cents: int
    at_risk_cents: int
    # Lowest point if the owner's what-ifs were removed (equal to lowest when there are none).
    lowest_without_what_ifs_cents: int
    what_if_count: int


class Week(BaseModel):
    start: date
    end: date
    in_cents: int
    out_cents: int
    net_cents: int
    closing_cents: int
    lowest_cents: int
    lowest_date: date
    short: bool  # the balance drops below zero at some point this week


class CashEvent(BaseModel):
    id: str
    date: date
    end_date: date | None = None  # set for grouped lines (a week of card sales)
    amount_cents: int
    label: str
    category: str
    origin: Origin
    # Set when a plan row moved or added this item: who did it, and which row.
    changed_by: Literal["plan", "what_if"] | None = None
    adjustment_id: int | None = None


class Adjustment(BaseModel):
    id: int
    kind: str
    source: Literal["agent", "user"]
    ref_id: str | None
    on_date: date | None
    amount_cents: int
    label: str
    note: str
    created_at: str
    removable: bool


class InvoiceOption(BaseModel):
    id: str
    customer: str
    number: str
    amount_cents: int
    status: Literal["open", "overdue"]
    expected_date: date | None  # None: overdue and not expected (at risk) or beyond 90 days


class BillOption(BaseModel):
    id: str
    supplier: str
    description: str
    amount_cents: int
    due_date: date
    latest_date: date
    planned_date: date | None


class CashflowOut(BaseModel):
    summary: CashflowSummary
    weeks: list[Week]
    events: list[CashEvent]
    adjustments: list[Adjustment]
    invoices: list[InvoiceOption]
    bills: list[BillOption]


class WhatIfIn(BaseModel):
    kind: WhatIfKind
    on_date: date
    ref_id: str | None = Field(default=None, max_length=128)
    amount_cents: int = 0  # one_off only: positive = money in, negative = money out
    label: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _check(self) -> WhatIfIn:
        if self.kind in ("collection", "bill_date") and not self.ref_id:
            raise ValueError("Choose the invoice or bill this what-if is about")
        if self.kind == "one_off":
            if not self.label.strip():
                raise ValueError("Give the one-off a name")
            if self.amount_cents == 0 or abs(self.amount_cents) > MAX_ONE_OFF_CENTS:
                raise ValueError("Enter an amount between €0.01 and €10,000,000")
        return self


# ---- Helpers ----------------------------------------------------------------------
def _origin(source: str) -> Origin:
    prefix = source.split(":", 1)[0]
    if source == "forecast":
        return "sales_model"
    if source == "plan:one_off":
        return "what_if"
    return {
        "recurring": "recurring",
        "invoice": "invoice",
        "bill": "bill",
        "vat": "vat",
        "rule": "rule",
        "plan": "plan",
    }.get(prefix, "recurring")  # type: ignore[return-value]


def _weeks(f: Forecast) -> list[Week]:
    """Monday-to-Sunday weeks; the first and last may be partial."""
    weeks: list[Week] = []
    current: list[dict] = []
    for p in f.points:
        d = date.fromisoformat(p["date"])
        if current and d.weekday() == 0:
            weeks.append(_week(current))
            current = []
        current.append(p)
    if current:
        weeks.append(_week(current))
    return weeks


def _week(points: list[dict]) -> Week:
    low = min(points, key=lambda p: p["balance_cents"])
    in_cents = sum(p["inflow_cents"] for p in points)
    out_cents = sum(p["outflow_cents"] for p in points)
    return Week(
        start=date.fromisoformat(points[0]["date"]),
        end=date.fromisoformat(points[-1]["date"]),
        in_cents=in_cents,
        out_cents=out_cents,
        net_cents=in_cents + out_cents,
        closing_cents=points[-1]["balance_cents"],
        lowest_cents=low["balance_cents"],
        lowest_date=date.fromisoformat(low["date"]),
        short=low["balance_cents"] < 0,
    )


def _events(f: Forecast, rows: list[PlanAdjustment]) -> list[CashEvent]:
    """Every expected payment; daily card sales are grouped per week to keep the list readable."""
    # Which plan row (if any) decided the date of each invoice/bill: the last active one wins.
    owner_of: dict[str, PlanAdjustment] = {}
    for r in rows:
        if r.ref_id and r.kind == "collection":
            owner_of[f"invoice:{r.ref_id}"] = r
        elif r.ref_id and r.kind in ("bill_date", "bill_paid"):
            owner_of[f"bill:{r.ref_id}"] = r
    extras = [r for r in rows if r.kind in ("one_off", "financing")]

    out: list[CashEvent] = []
    card_weeks: dict[date, list[Event]] = defaultdict(list)
    for e in f.events:
        if e.category == "card_sales":
            card_weeks[e.date - timedelta(days=e.date.weekday())].append(e)
            continue
        row = owner_of.get(e.source)
        label = e.label
        if e.source.startswith("plan:"):
            row = next(
                (
                    r
                    for r in extras
                    if r.on_date == e.date
                    and (r.amount_cents == e.amount_cents or r.kind == "financing")
                    and f"plan:{r.kind}" == e.source
                ),
                None,
            )
        if row is not None and row.source == "user":
            label = label.replace(" (chased)", "")
        out.append(
            CashEvent(
                id=f"{e.source}:{e.date.isoformat()}:{len(out)}",
                date=e.date,
                amount_cents=e.amount_cents,
                label=label,
                category=e.category,
                origin=_origin(e.source),
                changed_by=(
                    None if row is None else ("what_if" if row.source == "user" else "plan")
                ),
                adjustment_id=row.id if row is not None else None,
            )
        )
    for monday, items in card_weeks.items():
        first, last = min(i.date for i in items), max(i.date for i in items)
        out.append(
            CashEvent(
                id=f"forecast:card_sales:{monday.isoformat()}",
                date=first,
                end_date=last if last != first else None,
                amount_cents=sum(i.amount_cents for i in items),
                label="Card sales",
                category="card_sales",
                origin="sales_model",
            )
        )
    out.sort(key=lambda e: (e.date, -e.amount_cents))
    return out


def _adjustment_out(r: PlanAdjustment) -> Adjustment:
    return Adjustment(
        id=r.id,
        kind=r.kind,
        source="user" if r.source == "user" else "agent",
        ref_id=r.ref_id,
        on_date=r.on_date,
        amount_cents=r.amount_cents,
        label=r.label,
        note=r.note,
        created_at=r.created_at.isoformat(),
        removable=r.source == "user",
    )


def _invoice_options(invoices: list[Invoice], f: Forecast) -> list[InvoiceOption]:
    expected = {e.source: e.date for e in f.events if e.source.startswith("invoice:")}
    return [
        InvoiceOption(
            id=i.invoice_id,
            customer=i.customer_name,
            number=i.number,
            amount_cents=i.amount_cents,
            status="overdue" if i.status == InvoiceStatus.OVERDUE else "open",
            expected_date=expected.get(f"invoice:{i.invoice_id}"),
        )
        for i in invoices
        if i.status in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE)
    ]


def _bill_options(bills: list[Bill], f: Forecast, paid: set[str]) -> list[BillOption]:
    planned = {e.source: e.date for e in f.events if e.source.startswith("bill:")}
    return [
        BillOption(
            id=b.bill_id,
            supplier=b.supplier_name,
            description=b.description,
            amount_cents=b.amount_cents,
            due_date=b.due_date,
            latest_date=b.latest_date,
            planned_date=planned.get(f"bill:{b.bill_id}"),
        )
        for b in bills
        if b.bill_id not in paid  # already sent to the bank: nothing left to move
    ]


async def _gather(db: Session, bank: BankClient, jinius: JiniusClient) -> service.Inputs:
    conn = active_connection(db)
    try:
        return await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e


# ---- Endpoints ----------------------------------------------------------------------
@router.get("", response_model=CashflowOut)
async def get_cashflow(db: DbDep, bank: BankDep, jinius: JiniusDep) -> CashflowOut:
    inputs = await _gather(db, bank, jinius)
    rows = service.active_adjustments(db)
    adj = service.adjustments_from_rows(inputs, rows)
    current = service.run(inputs, adj)
    user_rows = [r for r in rows if r.source == "user"]
    without = (
        service.run(
            inputs, service.adjustments_from_rows(inputs, [r for r in rows if r not in user_rows])
        )
        if user_rows
        else current
    )
    total_in = sum(p["inflow_cents"] for p in current.points)
    total_out = sum(p["outflow_cents"] for p in current.points)
    return CashflowOut(
        summary=CashflowSummary(
            today=inputs.today,
            horizon_end=inputs.today + timedelta(days=HORIZON_DAYS - 1),
            opening_balance_cents=current.opening_balance_cents,
            total_in_cents=total_in,
            total_out_cents=total_out,
            closing_balance_cents=current.points[-1]["balance_cents"],
            lowest_balance_cents=current.lowest_balance_cents,
            lowest_date=current.lowest_date,
            first_negative_date=current.first_negative_date,
            gap_cents=current.gap_cents,
            at_risk_cents=current.at_risk_cents,
            lowest_without_what_ifs_cents=without.lowest_balance_cents,
            what_if_count=len(user_rows),
        ),
        weeks=_weeks(current),
        events=_events(current, rows),
        adjustments=[_adjustment_out(r) for r in reversed(rows)],
        invoices=_invoice_options(inputs.invoices, current),
        bills=_bill_options(inputs.bills, current, adj.paid_bills),
    )


def _describe(body: WhatIfIn, inputs: service.Inputs) -> tuple[str, str, str]:
    """(stored label, English summary, Greek summary) for a what-if; 422 if the ref is unknown."""
    when_en, when_el = day(body.on_date), day(body.on_date, "el")
    if body.kind == "collection":
        inv = next((i for i in inputs.invoices if i.invoice_id == body.ref_id), None)
        if inv is None or inv.status not in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE):
            raise HTTPException(status_code=422, detail="That invoice isn't open")
        label = f"{inv.customer_name}, invoice {inv.number}"
        return (
            label,
            f"{inv.customer_name} pays invoice {inv.number} ({eur(inv.amount_cents)}) on {when_en}",
            f"Ο πελάτης {inv.customer_name} εξοφλεί το τιμολόγιο {inv.number} "
            f"({eur(inv.amount_cents, 'el')}) στις {when_el}",
        )
    if body.kind == "bill_date":
        bill = next((b for b in inputs.bills if b.bill_id == body.ref_id), None)
        if bill is None:
            raise HTTPException(status_code=422, detail="That bill isn't open")
        label = f"{bill.supplier_name}: {bill.description}"
        return (
            label,
            f"Pay {bill.supplier_name} ({eur(bill.amount_cents)}) on {when_en}",
            f"Πληρωμή στον προμηθευτή {bill.supplier_name} ({eur(bill.amount_cents, 'el')}) "
            f"στις {when_el}",
        )
    label = body.label.strip()
    amount_en, amount_el = eur(abs(body.amount_cents)), eur(abs(body.amount_cents), "el")
    if body.amount_cents > 0:
        return (
            label,
            f"One-off income: {label}, {amount_en} on {when_en}",
            f"Έκτακτη είσπραξη: {label}, {amount_el} στις {when_el}",
        )
    return (
        label,
        f"One-off expense: {label}, {amount_en} on {when_en}",
        f"Έκτακτο έξοδο: {label}, {amount_el} στις {when_el}",
    )


@router.post("/what-ifs", response_model=Adjustment, status_code=201)
async def add_what_if(body: WhatIfIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> Adjustment:
    active_user = db.scalar(
        select(func.count())
        .select_from(PlanAdjustment)
        .where(PlanAdjustment.active.is_(True), PlanAdjustment.source == "user")
    )
    if (active_user or 0) >= MAX_WHAT_IFS:
        raise HTTPException(
            status_code=409,
            detail=f"You can have up to {MAX_WHAT_IFS} what-ifs. Remove one to add another.",
        )
    inputs = await _gather(db, bank, jinius)
    last = inputs.today + timedelta(days=HORIZON_DAYS - 1)
    if not inputs.today <= body.on_date <= last:
        raise HTTPException(
            status_code=422,
            detail=f"Pick a date between {day(inputs.today)} and {day(last)}",
        )
    if (
        body.kind == "bill_date"
        and body.ref_id in service.adjustments_from_db(db, inputs).paid_bills
    ):
        raise HTTPException(status_code=409, detail="That bill has already been sent for payment")
    label, summary, summary_el = _describe(body, inputs)

    # One what-if per invoice or bill: a new one replaces the owner's earlier one.
    replaced = []
    if body.ref_id and body.kind != "one_off":
        for r in service.active_adjustments(db, source="user"):
            if r.kind == body.kind and r.ref_id == body.ref_id:
                r.active = False
                replaced.append(r.id)

    row = PlanAdjustment(
        kind=body.kind,
        ref_id=body.ref_id if body.kind != "one_off" else None,
        on_date=body.on_date,
        amount_cents=body.amount_cents if body.kind == "one_off" else 0,
        label=label,
        note=body.note.strip(),
        source="user",
    )
    db.add(row)
    db.flush()
    audit.record(
        db,
        actor="user",
        action="cashflow.what_if.added",
        entity_type="plan_adjustment",
        entity_id=str(row.id),
        summary=f"What-if added: {summary}",
        summary_el=f"Νέο σενάριο: {summary_el}",
        details={
            "kind": body.kind,
            "ref_id": row.ref_id,
            "on_date": body.on_date.isoformat(),
            "amount_cents": row.amount_cents,
            "replaced": replaced,
        },
    )
    db.commit()
    db.refresh(row)
    return _adjustment_out(row)


@router.delete("/what-ifs/{adjustment_id}", response_model=Adjustment)
def remove_what_if(adjustment_id: int, db: DbDep) -> Adjustment:
    row = db.get(PlanAdjustment, adjustment_id)
    if row is None or not row.active:
        raise HTTPException(status_code=404, detail="What-if not found")
    if row.source != "user":
        raise HTTPException(status_code=403, detail="This change is part of Tameio's approved plan")
    row.active = False
    when_en = day(row.on_date) if row.on_date else ""
    when_el = day(row.on_date, "el") if row.on_date else ""
    audit.record(
        db,
        actor="user",
        action="cashflow.what_if.removed",
        entity_type="plan_adjustment",
        entity_id=str(row.id),
        summary=f"What-if removed: {row.label}, {when_en}",
        summary_el=f"Αφαιρέθηκε σενάριο: {row.label}, {when_el}",
        details={"kind": row.kind, "ref_id": row.ref_id},
    )
    db.commit()
    db.refresh(row)
    return _adjustment_out(row)
