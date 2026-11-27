"""Reports page: how the business has actually been doing, from the last six months of bank data.

Everything here is history (bank transactions and Jinius invoices), with one exception: the
current month is still running, so it also carries what the forecast expects for the rest of it,
clearly separated from what already happened. Categories come from the forecast engine's
`categorise()` so they match the rest of the app.

Card sales are counted on the day they were made: JCC pays them into the account the next day.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit, reports_pdf
from app.config import get_settings
from app.db import get_db
from app.forecast import service
from app.forecast.engine import Forecast, categorise, customer_delays
from app.integrations.bank.base import BankClient, Transaction
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import Invoice, InvoiceStatus, JiniusClient
from app.routers.cashflow import _gather
from app.routers.profile import _current, _out

router = APIRouter(prefix="/reports", tags=["reports"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]

SALES = {"card_sales", "cash_deposit", "customer_receipt", "other_income"}
# Not running costs: VAT is the state's money passing through, drawings are the owner's pay.
NOT_RUNNING = {"vat", "drawings"}
TREND_DAYS = 91
PeriodKey = Literal["last_month", "last_3_months", "six_months"]


# ---- Response models -----------------------------------------------------------------
class Month(BaseModel):
    month: str  # "2026-10"
    start: date
    end: date  # last day with data (yesterday for the current month)
    partial: bool
    in_cents: int
    out_cents: int  # negative
    net_cents: int
    sales_cents: int
    running_costs_cents: int  # negative; excludes VAT and owner drawings
    # Current month only: what the forecast still expects between today and the month end.
    expected_in_cents: int = 0
    expected_out_cents: int = 0


class CategoryAmount(BaseModel):
    category: str
    amount_cents: int  # positive: money that went out
    share: float  # of all money out in the period, 0..1


class SpendingPeriod(BaseModel):
    key: PeriodKey
    start: date
    end: date
    total_out_cents: int
    categories: list[CategoryAmount]


class WeekdayAverage(BaseModel):
    weekday: int  # 0 = Monday
    average_cents: int
    days: int


class DailySales(BaseModel):
    date: date
    card_cents: int
    average_7d_cents: int | None  # trailing 7-day average, once there are 7 days


class Customer(BaseModel):
    name: str
    invoiced_cents: int
    invoices: int
    share: float  # of everything invoiced in the period
    avg_days_to_pay: float | None  # issue -> paid, paid invoices only
    avg_days_late: float | None  # due -> paid
    outstanding_cents: int
    overdue_cents: int


class Supplier(BaseModel):
    name: str
    spent_cents: int
    payments: int
    share: float  # of all supplier spend


class KeyFigures(BaseModel):
    full_months: int
    first_full_month: str
    last_full_month: str
    avg_sales_cents: int
    avg_running_costs_cents: int  # positive
    avg_left_cents: int  # sales minus running costs, before VAT and drawings
    avg_vat_cents: int
    avg_drawings_cents: int
    supplier_share: float  # supplier payments / sales, full months
    last_month_sales_cents: int
    balance_cents: int
    avg_daily_out_cents: int  # every payment, full months
    runway_days: int
    avg_days_to_pay: float | None  # invoice issued -> paid, weighted by amount
    payment_terms_days: int
    outstanding_cents: int
    overdue_cents: int


class ReportsOut(BaseModel):
    today: date
    history_start: date
    months: list[Month]
    spending: list[SpendingPeriod]
    weekdays: list[WeekdayAverage]
    daily: list[DailySales]
    customers: list[Customer]
    suppliers: list[Supplier]
    key: KeyFigures


# ---- Pure helpers (tested directly) ----------------------------------------------------
def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def report_months(history_start: date, today: date) -> list[tuple[date, date, bool]]:
    """(first day, last day with data, partial) for each month that starts inside the history.

    A month that began before the history did is left out rather than shown half empty.
    """
    first = history_start if history_start.day == 1 else next_month(history_start)
    out = []
    m = first
    while m <= today:
        end = min(next_month(m) - timedelta(days=1), today - timedelta(days=1))
        if end >= m:
            out.append((m, end, end < next_month(m) - timedelta(days=1)))
        m = next_month(m)
    return out


def supplier_name(description: str) -> str:
    return description.split(",")[0].strip()


def card_sales_by_day(history: list[Transaction]) -> dict[date, int]:
    """Card sales per trading day (a settlement on day D is the sales of day D-1)."""
    by_day: dict[date, int] = defaultdict(int)
    for t in history:
        if categorise(t) == "card_sales":
            by_day[t.posting_date - timedelta(days=1)] += t.amount_cents
    return dict(by_day)


def _sum(txs: list[Transaction], pred) -> int:
    return sum(t.amount_cents for t in txs if pred(t))


def build_month(txs: list[Transaction], start: date, end: date, partial: bool) -> Month:
    inside = [t for t in txs if start <= t.posting_date <= end]
    in_c = _sum(inside, lambda t: t.amount_cents > 0)
    out_c = _sum(inside, lambda t: t.amount_cents < 0)
    return Month(
        month=start.strftime("%Y-%m"),
        start=start,
        end=end,
        partial=partial,
        in_cents=in_c,
        out_cents=out_c,
        net_cents=in_c + out_c,
        sales_cents=_sum(inside, lambda t: categorise(t) in SALES and t.amount_cents > 0),
        running_costs_cents=_sum(
            inside, lambda t: t.amount_cents < 0 and categorise(t) not in NOT_RUNNING
        ),
    )


def spending(txs: list[Transaction], key: PeriodKey, start: date, end: date) -> SpendingPeriod:
    by_cat: dict[str, int] = defaultdict(int)
    for t in txs:
        if start <= t.posting_date <= end and t.amount_cents < 0:
            by_cat[categorise(t)] += -t.amount_cents
    total = sum(by_cat.values())
    cats = sorted(by_cat.items(), key=lambda kv: -kv[1])
    return SpendingPeriod(
        key=key,
        start=start,
        end=end,
        total_out_cents=total,
        categories=[
            CategoryAmount(category=c, amount_cents=a, share=a / total if total else 0.0)
            for c, a in cats
        ],
    )


def weekday_averages(by_day: dict[date, int]) -> list[WeekdayAverage]:
    groups: dict[int, list[int]] = defaultdict(list)
    for d, cents in by_day.items():
        groups[d.weekday()].append(cents)
    return [
        WeekdayAverage(
            weekday=w,
            average_cents=round(statistics.fmean(groups[w])) if groups[w] else 0,
            days=len(groups[w]),
        )
        for w in range(7)
    ]


def daily_trend(by_day: dict[date, int], last_day: date, days: int) -> list[DailySales]:
    """The last `days` trading days with a trailing 7-day average (computed on the full history)."""
    first = last_day - timedelta(days=days - 1)
    out = []
    for i in range(days):
        d = first + timedelta(days=i)
        window = [by_day.get(d - timedelta(days=k)) for k in range(7)]
        known = [w for w in window if w is not None]
        out.append(
            DailySales(
                date=d,
                card_cents=by_day.get(d, 0),
                average_7d_cents=round(statistics.fmean(known)) if len(known) == 7 else None,
            )
        )
    return out


def customers(invoices: list[Invoice], since: date) -> list[Customer]:
    delays = customer_delays(invoices)
    rows: dict[str, list[Invoice]] = defaultdict(list)
    for inv in invoices:
        if inv.issue_date >= since and inv.status != InvoiceStatus.CANCELLED:
            rows[inv.customer_name].append(inv)
    total = sum(i.amount_cents for invs in rows.values() for i in invs)
    out = []
    for name, invs in rows.items():
        paid = [i for i in invs if i.status == InvoiceStatus.PAID and i.paid_date]
        out.append(
            Customer(
                name=name,
                invoiced_cents=sum(i.amount_cents for i in invs),
                invoices=len(invs),
                share=sum(i.amount_cents for i in invs) / total if total else 0.0,
                # Same "usually" measure as the invoices page and the forecast: the median.
                avg_days_to_pay=(
                    float(
                        statistics.median((i.due_date - i.issue_date).days for i in paid)
                        + delays.get(invs[0].customer_id or "", 0)
                    )
                    if paid
                    else None
                ),
                avg_days_late=(float(delays.get(invs[0].customer_id or "", 0)) if paid else None),
                outstanding_cents=sum(
                    i.amount_cents
                    for i in invs
                    if i.status in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE)
                ),
                overdue_cents=sum(
                    i.amount_cents for i in invs if i.status == InvoiceStatus.OVERDUE
                ),
            )
        )
    return sorted(out, key=lambda c: -c.invoiced_cents)


def suppliers(txs: list[Transaction]) -> list[Supplier]:
    spent: dict[str, list[int]] = defaultdict(list)
    for t in txs:
        if t.amount_cents < 0 and categorise(t) == "supplier":
            spent[supplier_name(t.description)].append(-t.amount_cents)
    total = sum(sum(v) for v in spent.values())
    rows = [
        Supplier(name=n, spent_cents=sum(v), payments=len(v), share=sum(v) / total if total else 0)
        for n, v in spent.items()
    ]
    return sorted(rows, key=lambda s: -s.spent_cents)


def days_to_pay(invoices: list[Invoice], since: date) -> float | None:
    """Average days from invoice to payment, weighted by amount (paid invoices since `since`)."""
    paid = [
        i
        for i in invoices
        if i.status == InvoiceStatus.PAID and i.paid_date and i.paid_date >= since
    ]
    weight = sum(i.amount_cents for i in paid)
    if not weight:
        return None
    total = sum((i.paid_date - i.issue_date).days * i.amount_cents for i in paid)  # type: ignore[operator]
    return round(total / weight, 1)


def build_report(inputs: service.Inputs, expected: list[tuple[date, int]]) -> ReportsOut:
    """`expected` = forecast (date, cents) items for the rest of the current month."""
    today = inputs.today
    txs = [t for t in inputs.history if t.posting_date < today]
    history_start = min((t.posting_date for t in txs), default=today)

    months = [build_month(txs, s, e, p) for s, e, p in report_months(history_start, today)]
    if months and months[-1].partial:
        cur = months[-1]
        cur.expected_in_cents = sum(c for _, c in expected if c > 0)
        cur.expected_out_cents = sum(c for _, c in expected if c < 0)
    full = [m for m in months if not m.partial]
    n = len(full) or 1

    last_full = full[-1] if full else (months[-1] if months else None)
    periods: list[SpendingPeriod] = []
    if last_full:
        three = full[-3:] if full else [last_full]
        periods = [
            spending(txs, "last_month", last_full.start, last_full.end),
            spending(txs, "last_3_months", three[0].start, three[-1].end),
            spending(txs, "six_months", months[0].start, months[-1].end),
        ]

    by_day = card_sales_by_day(txs)
    last_sale_day = max(by_day, default=today - timedelta(days=2))
    since = months[0].start if months else history_start

    full_txs = [t for t in txs if full and full[0].start <= t.posting_date <= full[-1].end]
    full_days = sum((m.end - m.start).days + 1 for m in full) or 1
    sales = sum(m.sales_cents for m in full)
    running = -sum(m.running_costs_cents for m in full)
    daily_out = round(-sum(m.out_cents for m in full) / full_days)
    terms = [(i.due_date - i.issue_date).days for i in inputs.invoices]
    open_invs = [
        i for i in inputs.invoices if i.status in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE)
    ]

    key = KeyFigures(
        full_months=len(full),
        first_full_month=full[0].month if full else "",
        last_full_month=full[-1].month if full else "",
        avg_sales_cents=round(sales / n),
        avg_running_costs_cents=round(running / n),
        avg_left_cents=round(sales / n) - round(running / n),
        avg_vat_cents=round(-_sum(full_txs, lambda t: categorise(t) == "vat") / n),
        avg_drawings_cents=round(-_sum(full_txs, lambda t: categorise(t) == "drawings") / n),
        supplier_share=(
            -_sum(full_txs, lambda t: categorise(t) == "supplier" and t.amount_cents < 0) / sales
            if sales
            else 0.0
        ),
        last_month_sales_cents=full[-1].sales_cents if full else 0,
        balance_cents=inputs.opening_balance_cents,
        avg_daily_out_cents=daily_out,
        runway_days=max(0, inputs.opening_balance_cents // daily_out) if daily_out else 0,
        avg_days_to_pay=days_to_pay(inputs.invoices, since),
        payment_terms_days=round(statistics.median(terms)) if terms else 30,
        outstanding_cents=sum(i.amount_cents for i in open_invs),
        overdue_cents=sum(i.amount_cents for i in open_invs if i.status == InvoiceStatus.OVERDUE),
    )

    return ReportsOut(
        today=today,
        history_start=history_start,
        months=months,
        spending=periods,
        weekdays=weekday_averages(
            {d: c for d, c in by_day.items() if d >= history_start and d <= last_sale_day}
        ),
        daily=daily_trend(by_day, last_sale_day, TREND_DAYS),
        customers=customers(inputs.invoices, since),
        suppliers=suppliers([t for t in txs if t.posting_date >= since]),
        key=key,
    )


# ---- Endpoints ------------------------------------------------------------------------
async def _report(
    db: Session, bank: BankClient, jinius: JiniusClient
) -> tuple[service.Inputs, Forecast, ReportsOut]:
    """The page's report plus the forecast it used (the dashboard's: plan and what-ifs)."""
    inputs = await _gather(db, bank, jinius)
    month_end = next_month(inputs.today) - timedelta(days=1)
    forecast = service.run(inputs, service.adjustments_from_db(db, inputs))
    expected = [
        (e.date, e.amount_cents) for e in forecast.events if inputs.today <= e.date <= month_end
    ]
    return inputs, forecast, build_report(inputs, expected)


@router.get("", response_model=ReportsOut)
async def get_reports(db: DbDep, bank: BankDep, jinius: JiniusDep) -> ReportsOut:
    return (await _report(db, bank, jinius))[2]


@router.get(
    "/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def get_reports_pdf(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    lang: Annotated[Literal["en", "el"], Query()] = "en",
    kind: Annotated[Literal["report", "lender"], Query()] = "report",
) -> Response:
    """The same report as a printable A4 PDF (with the 90-day outlook), in English or Greek.
    `kind=lender` adds the lender pack for a business banker (B9, app/lender_pack.py)."""

    inputs, forecast, report = await _report(db, bank, jinius)
    pack = None
    if kind == "lender":
        from app import lender_pack
        from app.routers.bank import active_connection

        pack = await lender_pack.build(db, bank, active_connection(db).subscription_id, inputs)
    profile = _out(_current(db))
    name = (profile.name_el if lang == "el" and profile.name_el else profile.name) or ""
    account = inputs.account.iban or inputs.account.name or ""
    settings = get_settings()
    pdf = reports_pdf.render(
        report,
        forecast,
        lang=lang,
        business=name,
        account=account,
        generated=settings.today(),
        demo=settings.demo_story,
        lender=pack,
    )
    lender = pack is not None
    audit.record(
        db,
        actor="user",
        action="reports.export_lender_pack" if lender else "reports.export_pdf",
        entity_type="report",
        summary="Downloaded the lender pack as a PDF"
        if lender
        else "Downloaded the business report as a PDF",
        summary_el="Λήψη του φακέλου για την τράπεζα σε PDF"
        if lender
        else "Λήψη της αναφοράς της επιχείρησης σε PDF",
        details={"lang": lang, "bytes": len(pdf), "kind": kind},
    )
    db.commit()
    stamp = settings.today().isoformat()
    name = "pyxis-lender-pack" if lender else "pyxis-report"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}-{stamp}.pdf"'},
    )
