"""Financing home: the owner's cash gap, the Bank of Cyprus offer (if any) with its full repayment
schedule, indicative alternatives sized to this gap, and what a lender looks at.

Read only. Applying the offer goes through POST /proposals/{id}/approve, so the overview and the
plan stay consistent. All product figures are indicative; the lending decision is mocked.
"""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.financing import APR as LOAN_APR
from app.agents.financing import TERM_MONTHS as LOAN_TERM
from app.db import get_db
from app.forecast import service
from app.forecast.engine import Adjustments, Forecast, categorise
from app.integrations.bank.base import BankClient, Transaction
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import Invoice, InvoiceStatus, JiniusClient
from app.models import BusinessProfile, Proposal
from app.routers.bank import _bank_error, active_connection
from app.routers.reports import days_to_pay, next_month

router = APIRouter(prefix="/financing", tags=["financing"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]

# Indicative SME product terms for the comparison (illustrative, not offers).
OVERDRAFT_APR = 0.095  # charged only on the overdrawn balance, per day
OVERDRAFT_FEE_RATE = 0.01  # arrangement fee on the limit
OVERDRAFT_FEE_MIN = 10_000  # €100
INVOICE_ADVANCE_RATE = 0.80  # share of the invoice value paid out up front
INVOICE_FEE_RATE = 0.015  # service fee on the invoice value
INVOICE_APR = 0.08  # discount charge on the advance until the customer pays
INVOICE_DAYS = 45  # assumed time until the overdue customers pay
STEP = 50_000  # amounts are offered in €500 steps
# Indicative personal products for smart loans (app/loans): a Bank of Cyprus consumer loan and
# 0% card instalments at participating merchants (illustrative, not offers).
PERSONAL_LOAN_APR = 0.079
PERSONAL_LOAN_TERMS = (24, 36)
CARD_INSTALMENT_MONTHS = 6
CARD_INSTALMENT_MAX_CENTS = 300_000  # 0% instalments only up to €3,000
# Business working-capital line (smart loans): 12 months at the overdraft rate
WORKING_CAPITAL_LINE_APR = OVERDRAFT_APR
WORKING_CAPITAL_LINE_TERM = 12
BUFFER = 1.15  # +15% on top of the gap, as the Financing agent does


# --- Response models ---------------------------------------------------------------------
class Situation(BaseModel):
    gap_cents: int  # with the approved plan, before any financing
    lowest_balance_cents: int
    lowest_date: date
    first_negative_date: date | None
    baseline_gap_cents: int  # without any of Pyxis's actions
    closed_by_plan_cents: int
    pending_actions: int
    gap_if_pending_approved_cents: int
    cash_buffer_cents: int
    below_buffer_cents: int  # how far the lowest point sits under the owner's safety floor
    horizon_end: date


class ScheduleRow(BaseModel):
    n: int
    date: date
    payment_cents: int
    principal_cents: int
    interest_cents: int
    balance_cents: int


class PathPoint(BaseModel):
    date: date
    without_cents: int
    with_cents: int


class Offer(BaseModel):
    proposal_id: int
    status: Literal["proposed", "approved", "executed", "rejected", "failed"]
    product: str
    amount_cents: int
    payout_date: date
    apr: float
    term_months: int
    monthly_cents: int
    total_interest_cents: int
    total_repayable_cents: int
    gap_cents: int
    gap_date: date
    application_ref: str | None
    decided_at: date | None
    lowest_without_cents: int
    lowest_without_date: date
    lowest_with_cents: int
    lowest_with_date: date
    schedule: list[ScheduleRow]
    next_repayment: ScheduleRow | None
    paid_cents: int  # repaid so far (principal + interest)
    outstanding_cents: int  # principal still owed today
    repayments_in_forecast: bool
    repayments_in_horizon_cents: int
    path: list[PathPoint]


class Option(BaseModel):
    id: Literal["loan", "overdraft", "invoice"]
    amount_cents: int
    cost_cents: int
    apr: float
    covers_gap: bool
    months: int | None = None
    monthly_cents: int | None = None
    days_used: int | None = None
    fee_cents: int | None = None
    invoice_count: int | None = None
    invoice_total_cents: int | None = None
    chased_count: int | None = None  # overdue invoices the plan already counts as coming in
    days: int | None = None


class MonthSales(BaseModel):
    month: str  # YYYY-MM
    card_cents: int


class LenderView(BaseModel):
    months: list[MonthSales]
    avg_monthly_card_cents: int
    lowest_month_share: float  # lowest month / average (1.0 = perfectly steady)
    card_days_share: float  # share of trading days in the history with a card settlement
    invoices_paid: int
    invoices_paid_on_time: int
    avg_days_late: int
    overdue_count: int
    overdue_cents: int
    vat_returns_paid: int
    vat_returns_due: int
    regular_months_paid: int  # complete months in which rent and payroll both went out
    existing_loan_repayments: bool
    indicative_limit_cents: int


class FinancingOut(BaseModel):
    today: date
    situation: Situation
    offer: Offer | None
    options: list[Option]
    lender: LenderView


# --- Maths ---------------------------------------------------------------------------------
def round_up(cents: int) -> int:
    return int(math.ceil(cents * BUFFER / STEP) * STEP) if cents > 0 else 0


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(d.day, last))


def monthly_payment(principal: int, apr: float, months: int) -> int:
    r = apr / 12
    if r == 0:
        return round(principal / months)
    return round(principal * r / (1 - (1 + r) ** -months))


def schedule(principal: int, apr: float, months: int, payout: date) -> list[ScheduleRow]:
    """Standard annuity: equal monthly payments, interest on the remaining balance; the last
    payment absorbs the rounding so the loan ends at exactly zero."""
    r = apr / 12
    payment = monthly_payment(principal, apr, months)
    balance = principal
    rows = []
    for n in range(1, months + 1):
        interest = round(balance * r)
        principal_part = balance if n == months else min(balance, payment - interest)
        balance -= principal_part
        rows.append(
            ScheduleRow(
                n=n,
                date=add_months(payout, n),
                payment_cents=principal_part + interest,
                principal_cents=principal_part,
                interest_cents=interest,
                balance_cents=balance,
            )
        )
    return rows


def overdraft_interest(points: list[dict], apr: float) -> tuple[int, int]:
    """Interest on the overdrawn balance, day by day, and the number of days overdrawn."""
    overdrawn = [-p["balance_cents"] for p in points if p["balance_cents"] < 0]
    return round(sum(overdrawn) * apr / 365), len(overdrawn)


# --- Data helpers --------------------------------------------------------------------------
def _specs_of(p: Proposal) -> list[dict]:
    return list(p.payload.get("_adjustments", []))


def _apply(adj: Adjustments, specs: list[dict]) -> Adjustments:
    for s in specs:
        on = date.fromisoformat(s["on_date"]) if s.get("on_date") else None
        service.apply_adjustment(
            adj, s["kind"], s.get("ref_id"), on, s.get("amount_cents", 0), s.get("label", "")
        )
    return adj


def _cash_buffer(db: Session) -> int:
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    return row.cash_buffer_cents if row else 0


def _latest_offer(db: Session) -> Proposal | None:
    return db.scalars(
        select(Proposal)
        .where(Proposal.agent == "financing", Proposal.status != "expired")
        .order_by(Proposal.id.desc())
        .limit(1)
    ).first()


def lender_view(
    history: list[Transaction], invoices: list[Invoice], vat_calendar: list[dict], today: date
) -> LenderView:
    card_by_month: dict[str, int] = defaultdict(int)
    card_days: set[date] = set()
    for tx in history:
        if categorise(tx) == "card_sales":
            card_by_month[tx.posting_date.strftime("%Y-%m")] += tx.amount_cents
            card_days.add(tx.posting_date)
    # Complete months only: drop the first (partial) month of history and the current one.
    first = min((t.posting_date for t in history), default=today)
    full = sorted(
        m
        for m in card_by_month
        if m != today.strftime("%Y-%m") and not (m == first.strftime("%Y-%m") and first.day > 1)
    )
    months = [MonthSales(month=m, card_cents=card_by_month[m]) for m in full]
    avg = round(statistics.mean(m.card_cents for m in months)) if months else 0
    lowest_share = min(m.card_cents for m in months) / avg if avg else 0.0
    trading_days = sum(
        1 for i in range((today - first).days) if (first + timedelta(days=i)).weekday() < 6
    )

    paid = [i for i in invoices if i.status == InvoiceStatus.PAID and i.paid_date]
    late = [(i.paid_date - i.due_date).days for i in paid if i.paid_date]  # type: ignore[operator]
    overdue = [i for i in invoices if i.status == InvoiceStatus.OVERDUE]

    due_vat = [p for p in vat_calendar if first <= date.fromisoformat(p["due"]) < today]
    vat_paid = sum(
        1
        for p in due_vat
        if any(
            categorise(t) == "vat"
            and abs((t.posting_date - date.fromisoformat(p["due"])).days) <= 5
            for t in history
        )
    )
    regular: dict[str, set[str]] = defaultdict(set)
    for t in history:
        if categorise(t) in ("rent", "payroll"):
            regular[t.posting_date.strftime("%Y-%m")].add(categorise(t))
    loans = any(
        t.amount_cents < 0 and ("loan" in t.description.lower() or "δάνει" in t.description.lower())
        for t in history
    )
    return LenderView(
        months=months,
        avg_monthly_card_cents=avg,
        lowest_month_share=round(lowest_share, 3),
        card_days_share=round(min(1.0, len(card_days) / trading_days), 3) if trading_days else 0.0,
        invoices_paid=len(paid),
        invoices_paid_on_time=sum(1 for d in late if d <= 0),
        # Same figure as Reports ("time to get paid"), minus the usual terms.
        avg_days_late=max(
            0,
            round(
                (days_to_pay(invoices, next_month(first) if first.day > 1 else first) or 0)
                - _usual_terms(invoices)
            ),
        ),
        overdue_count=len(overdue),
        overdue_cents=sum(i.amount_cents for i in overdue),
        vat_returns_paid=vat_paid,
        vat_returns_due=len(due_vat),
        regular_months_paid=sum(1 for m in full if regular.get(m) == {"rent", "payroll"}),
        existing_loan_repayments=loans,
        # Rule of thumb for the "if you ever need it" figure: about one month of card sales.
        indicative_limit_cents=(avg // 100_000) * 100_000,
    )


def options_for(
    gap: int, without: Forecast, invoices: list[Invoice], chased: set[str], payout: date
) -> list[Option]:
    need = round_up(gap)
    monthly = monthly_payment(need, LOAN_APR, LOAN_TERM) if need else 0
    loan = Option(
        id="loan",
        amount_cents=need,
        cost_cents=sum(r.interest_cents for r in schedule(need, LOAN_APR, LOAN_TERM, payout)),
        apr=LOAN_APR,
        covers_gap=need >= gap,
        months=LOAN_TERM,
        monthly_cents=monthly,
    )
    interest, days_used = overdraft_interest(without.points, OVERDRAFT_APR)
    fee = max(OVERDRAFT_FEE_MIN, round(need * OVERDRAFT_FEE_RATE)) if need else 0
    overdraft = Option(
        id="overdraft",
        amount_cents=need,
        cost_cents=interest + fee,
        apr=OVERDRAFT_APR,
        covers_gap=need >= gap,
        days_used=days_used,
        fee_cents=fee,
    )
    overdue = [i for i in invoices if i.status == InvoiceStatus.OVERDUE]
    total = sum(i.amount_cents for i in overdue)
    advance = round(total * INVOICE_ADVANCE_RATE)
    # Invoices the plan already expects to be paid add no new cash at the gap: the advance is
    # settled when the customer pays. Only the unchased ones can close it.
    fresh = round(
        sum(i.amount_cents for i in overdue if i.invoice_id not in chased) * INVOICE_ADVANCE_RATE
    )
    inv_fee = round(total * INVOICE_FEE_RATE)
    invoice = Option(
        id="invoice",
        amount_cents=advance,
        cost_cents=inv_fee + round(advance * INVOICE_APR * INVOICE_DAYS / 365),
        apr=INVOICE_APR,
        covers_gap=gap > 0 and fresh >= gap,
        fee_cents=inv_fee,
        invoice_count=len(overdue),
        invoice_total_cents=total,
        chased_count=sum(1 for i in overdue if i.invoice_id in chased),
        days=INVOICE_DAYS,
    )
    return [loan, overdraft, invoice]


# --- Endpoint ------------------------------------------------------------------------------
@router.get("", response_model=FinancingOut)
async def get_financing(db: DbDep, bank: BankDep, jinius: JiniusDep) -> FinancingOut:
    conn = active_connection(db)
    try:
        inputs = await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    today = inputs.today
    rows = service.active_adjustments(db)
    without_adj = service.adjustments_from_rows(
        inputs, [r for r in rows if r.kind not in ("financing", "financing_repayment")]
    )
    without = service.run(inputs, without_adj)
    baseline = service.run(inputs, service.baseline_adjustments(db, inputs))

    pending = list(
        db.scalars(
            select(Proposal).where(Proposal.status == "proposed", Proposal.agent != "financing")
        ).all()
    )
    if_pending_adj = service.copy_adjustments(without_adj)
    for p in pending:
        _apply(if_pending_adj, _specs_of(p))
    if_pending = service.run(inputs, if_pending_adj) if pending else without

    buffer = _cash_buffer(db)
    situation = Situation(
        gap_cents=without.gap_cents,
        lowest_balance_cents=without.lowest_balance_cents,
        lowest_date=without.lowest_date,
        first_negative_date=without.first_negative_date,
        baseline_gap_cents=baseline.gap_cents,
        closed_by_plan_cents=max(0, baseline.gap_cents - without.gap_cents),
        pending_actions=sum(1 for p in pending if p.impact_cents > 0),
        gap_if_pending_approved_cents=if_pending.gap_cents,
        cash_buffer_cents=buffer,
        below_buffer_cents=max(0, buffer - without.lowest_balance_cents),
        horizon_end=today + timedelta(days=len(without.points) - 1),
    )

    offer = None
    proposal = _latest_offer(db)
    if proposal is not None:
        pl = proposal.payload
        res = proposal.result or {}
        amount = int(res.get("amount_cents", pl["amount_cents"]))
        payout = date.fromisoformat(str(res.get("payout_date", pl["payout_date"])))
        apr = float(pl.get("apr", LOAN_APR))
        term = int(pl.get("term_months", LOAN_TERM))
        with_adj = _apply(service.copy_adjustments(without_adj), _specs_of(proposal))
        with_fc = service.run(inputs, with_adj)
        rows_ = schedule(amount, apr, term, payout)
        horizon_end = situation.horizon_end
        executed = proposal.status == "executed"
        past = [r for r in rows_ if r.date <= today] if executed else []
        offer = Offer(
            proposal_id=proposal.id,
            status=proposal.status,  # type: ignore[arg-type]
            product=str(pl.get("product", "BoC working-capital loan")),
            amount_cents=amount,
            payout_date=payout,
            apr=apr,
            term_months=term,
            monthly_cents=rows_[0].payment_cents,
            total_interest_cents=sum(r.interest_cents for r in rows_),
            total_repayable_cents=sum(r.payment_cents for r in rows_),
            gap_cents=int(pl.get("gap_cents", 0)),
            gap_date=date.fromisoformat(str(pl.get("gap_date", payout.isoformat()))),
            application_ref=res.get("application_ref"),
            decided_at=proposal.decided_at.date() if proposal.decided_at else None,
            lowest_without_cents=without.lowest_balance_cents,
            lowest_without_date=without.lowest_date,
            lowest_with_cents=with_fc.lowest_balance_cents,
            lowest_with_date=with_fc.lowest_date,
            schedule=rows_,
            next_repayment=next((r for r in rows_ if r.date > today), None),
            paid_cents=sum(r.payment_cents for r in past),
            outstanding_cents=past[-1].balance_cents if past else amount,
            # Today the engine books the payout only; this flips once it books repayments too.
            repayments_in_forecast=any(
                e.category == "financing" and e.amount_cents < 0 for e in with_fc.events
            ),
            repayments_in_horizon_cents=sum(
                r.payment_cents for r in rows_ if r.date <= horizon_end
            ),
            path=[
                PathPoint(
                    date=a["date"], without_cents=a["balance_cents"], with_cents=b["balance_cents"]
                )
                for a, b in zip(without.points, with_fc.points, strict=True)
            ],
        )

    return FinancingOut(
        today=today,
        situation=situation,
        offer=offer,
        options=options_for(
            without.gap_cents,
            without,
            inputs.invoices,
            set(without_adj.collections),
            max(
                today + timedelta(days=1),
                (without.first_negative_date or today) - timedelta(days=3),
            ),
        ),
        lender=lender_view(inputs.history, inputs.invoices, inputs.vat_calendar, today),
    )


def _usual_terms(invoices: list[Invoice]) -> int:
    terms = [(i.due_date - i.issue_date).days for i in invoices]
    return round(statistics.median(terms)) if terms else 30
