"""90-day cash-flow forecast.

Pure functions: give it history, receivables, bills, the VAT calendar and any approved
adjustments, and it returns a daily balance path plus the events that explain it.

Components (each event carries its source so the UI can explain every euro):
1. Trading revenue: Holt-Winters (statsmodels) with weekly seasonality, fitted on daily
   card settlements after removing a bakery monthly-seasonality profile, then re-applied
   for the target month. Cash deposits follow the historical cash/card ratio (Mondays).
2. Recurring costs detected from history: monthly items (same counterparty in >= 3 months)
   and weekly/bi-weekly supplier runs.
3. Cypriot calendar rules: 13th salary in December; quarterly VAT due on the 10th of the
   second month after the quarter, estimated from the business's effective VAT rate.
4. Receivables: open invoices land on due date + that customer's average delay.
   Overdue invoices are treated as at risk (excluded) unless a collection is in progress.
5. Bills: on their due date, or the date a payment was rescheduled to.
"""

from __future__ import annotations

import re
import statistics
import warnings
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

from app.integrations.bank.base import Transaction
from app.integrations.jinius.base import Bill, Invoice, InvoiceStatus

HORIZON_DAYS = 90

# Monthly demand index for a Nicosia bakery (prior; later refined by the footfall signal).
SECTOR_SEASON = {
    1: 0.86,
    2: 0.93,
    3: 0.97,
    4: 1.05,
    5: 1.0,
    6: 0.95,
    7: 0.9,
    8: 0.82,
    9: 1.0,
    10: 1.0,
    11: 1.04,
    12: 1.32,
}

CATEGORY_RULES: list[tuple[str, str]] = [
    (r"card settlement|jcc settlement", "card_sales"),
    (r"cash deposit", "cash_deposit"),
    (r"^transfer from |inv-\d+", "customer_receipt"),
    (r"13th salary", "payroll_13th"),
    (r"payroll|salar", "payroll"),
    (r"social insurance|ghs", "social_insurance"),
    (r"\bvat\b", "vat"),
    (r"rent", "rent"),
    (r"electricity|eac|water", "utilities"),
    (r"terminal fees|bank charges|fees", "fees"),
    (r"drawings", "drawings"),
]


KNOWN_CATEGORIES = frozenset(c for _, c in CATEGORY_RULES) | {"supplier", "other_income"}


def categorise(tx: Transaction) -> str:
    if tx.category in KNOWN_CATEGORIES:  # imported statements arrive already categorised
        return tx.category
    text = tx.description.lower()
    for pattern, category in CATEGORY_RULES:
        if re.search(pattern, text):
            return category
    return "supplier" if tx.amount_cents < 0 else "other_income"


def counterparty(description: str) -> str:
    """Normalise a description into a stable counterparty key."""
    text = description.lower().split(",")[0]
    text = re.sub(r"\d+", "", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Adjustments:
    """Approved plan changes that the forecast must respect."""

    bill_dates: dict[str, date] = field(default_factory=dict)  # bill_id -> pay date
    collections: dict[str, date] = field(default_factory=dict)  # overdue invoice_id -> expected
    extra: list[tuple[date, int, str, str]] = field(
        default_factory=list
    )  # (date, cents, label, cat)
    revenue_uplift: dict[date, float] = field(default_factory=dict)  # day -> multiplier
    paid_bills: set[str] = field(default_factory=set)  # submitted to the bank; never pay twice


@dataclass
class Event:
    date: date
    amount_cents: int
    label: str
    category: str
    source: str  # "forecast" | "recurring" | "invoice:<id>" | "bill:<id>" | "vat:<period>" | ...


@dataclass
class Forecast:
    start: date
    opening_balance_cents: int
    points: list[dict]
    events: list[Event]
    lowest_balance_cents: int
    lowest_date: date
    first_negative_date: date | None
    vat: dict | None
    at_risk_cents: int

    @property
    def gap_cents(self) -> int:
        return max(0, -self.lowest_balance_cents)


def working_day(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _month_day(year: int, month: int, day: int) -> date:
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day, last))


def _last_working_day(year: int, month: int) -> date:
    d = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


# --- 1. Revenue ------------------------------------------------------------------
FLAT_SEASON = dict.fromkeys(range(1, 13), 1.0)  # no sector profile (imported statements)


def forecast_card_sales(
    history: list[Transaction], start: date, days: int, season: dict[int, float] | None = None
) -> list[int]:
    by_day: dict[date, int] = defaultdict(int)
    for tx in history:
        if categorise(tx) == "card_sales":
            # Settlements arrive the day after the sale; model the sale day.
            by_day[tx.posting_date - timedelta(days=1)] += tx.amount_cents
    # The revenue model doesn't depend on the plan, so agents simulating many plans reuse it.
    season_key = tuple(sorted((season or SECTOR_SEASON).items()))
    return list(_card_sales_cached(tuple(sorted(by_day.items())), start, days, season_key))


@lru_cache(maxsize=32)
def _card_sales_cached(
    series_items: tuple[tuple[date, int], ...],
    start: date,
    days: int,
    season_key: tuple[tuple[int, float], ...] = (),
) -> tuple[int, ...]:
    season = dict(season_key) or SECTOR_SEASON
    return tuple(_fit_card_sales(dict(series_items), start, days, season))


def _fit_card_sales(
    by_day: dict[date, int], start: date, days: int, season: dict[int, float] | None = None
) -> list[int]:
    profile = season or SECTOR_SEASON
    if not by_day:
        return [0] * days
    first, last = min(by_day), max(by_day)
    series = []
    d = first
    while d <= last:
        series.append(by_day.get(d, 0) / profile[d.month])
        d += timedelta(days=1)

    level_by_dow: list[float]
    try:
        import numpy as np
        from statsmodels.tsa.holtwinters import ExponentialSmoothing

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = ExponentialSmoothing(
                np.asarray(series[-140:], dtype=float),
                trend=None,
                seasonal="mul",
                seasonal_periods=7,
                initialization_method="estimated",
            ).fit()
        # Map forecast steps (continuing from `last`) onto calendar days.
        steps = (start - last).days + days
        fc = model.forecast(steps)
        out_base = list(fc[-days:])
        level_by_dow = []
    except Exception:  # pragma: no cover - fallback if statsmodels is unavailable
        level_by_dow = [0.0] * 7
        counts = [0] * 7
        d = first
        for v in series:
            level_by_dow[d.weekday()] += v
            counts[d.weekday()] += 1
            d += timedelta(days=1)
        level_by_dow = [lv / max(c, 1) for lv, c in zip(level_by_dow, counts, strict=True)]
        out_base = []

    out = []
    for i in range(days):
        day = start + timedelta(days=i)
        base = out_base[i] if out_base else level_by_dow[day.weekday()]
        out.append(int(max(base, 0) * profile[day.month]))
    return out


OTHER_INCOME_WEEKS = 12


def other_income_events(history: list[Transaction], start: date, end: date) -> list[Event]:
    """Imported statements have no invoices: money in that isn't card sales or cash (transfers
    from customers, other receipts) is projected at its recent weekly average, once a week on the
    weekday it usually arrives."""
    since = start - timedelta(weeks=OTHER_INCOME_WEEKS)
    txs = [
        t
        for t in history
        if t.amount_cents > 0
        and since <= t.posting_date < start
        and categorise(t) in ("customer_receipt", "other_income")
    ]
    if not txs:
        return []
    first = min(t.posting_date for t in history)
    weeks = max(1, min(OTHER_INCOME_WEEKS, ((start - max(first, since)).days + 6) // 7))
    weekly = sum(t.amount_cents for t in txs) // weeks
    if weekly <= 0:
        return []
    weekday = statistics.mode(t.posting_date.weekday() for t in txs)
    d = start + timedelta(days=(weekday - start.weekday()) % 7)
    events = []
    while d <= end:
        events.append(Event(d, weekly, "Other money in (average)", "other_income", "forecast"))
        d += timedelta(days=7)
    return events


def cash_ratio(history: list[Transaction]) -> float:
    card = sum(t.amount_cents for t in history if categorise(t) == "card_sales")
    cash = sum(t.amount_cents for t in history if categorise(t) == "cash_deposit")
    return cash / card if card else 0.0


# --- 2. Recurring costs ---------------------------------------------------------------
@dataclass
class Recurring:
    key: str
    label: str
    category: str
    cadence: str  # "monthly" | "weekly" | "biweekly"
    amount_cents: int
    day: int  # day of month (monthly) or weekday (weekly)
    anchor: date | None = None  # last occurrence (weekly/biweekly)


def detect_recurring(history: list[Transaction], today: date) -> list[Recurring]:
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for tx in history:
        cat = categorise(tx)
        if tx.amount_cents < 0 and cat not in ("vat", "payroll_13th"):
            groups[counterparty(tx.description)].append(tx)

    found: list[Recurring] = []
    for key, txs in groups.items():
        txs.sort(key=lambda t: t.posting_date)
        months = {(t.posting_date.year, t.posting_date.month) for t in txs}
        gaps = [(b.posting_date - a.posting_date).days for a, b in zip(txs, txs[1:], strict=False)]
        recent = [t.amount_cents for t in txs[-3:]]
        label = txs[-1].description.split(",")[0]
        cat = categorise(txs[-1])
        if len(txs) >= 4 and gaps and statistics.median(gaps) <= 8:
            found.append(
                Recurring(
                    key,
                    label,
                    cat,
                    "weekly",
                    int(statistics.median(recent)),
                    txs[-1].posting_date.weekday(),
                    txs[-1].posting_date,
                )
            )
        elif len(txs) >= 3 and gaps and 12 <= statistics.median(gaps) <= 16:
            found.append(
                Recurring(
                    key,
                    label,
                    cat,
                    "biweekly",
                    int(statistics.median(recent)),
                    txs[-1].posting_date.weekday(),
                    txs[-1].posting_date,
                )
            )
        elif len(months) >= 3:
            if cat == "payroll":
                day = 31  # last working day
            else:
                day = int(statistics.median(t.posting_date.day for t in txs[-4:]))
            found.append(Recurring(key, label, cat, "monthly", int(statistics.median(recent)), day))
    return found


def project_recurring(
    items: list[Recurring], start: date, end: date, bills: list[Bill]
) -> list[Event]:
    events: list[Event] = []
    bill_days: dict[str, list[tuple[date, int]]] = defaultdict(list)
    for b in bills:
        bill_days[counterparty(b.supplier_name)].append((b.due_date, b.amount_cents))

    def near_bill(r: Recurring, d: date) -> bool:
        """An open bill already covers this occurrence (same supplier, date and size)."""
        return any(
            abs((d - bd).days) <= 4 and 0.6 <= amount / max(-r.amount_cents, 1) <= 1.6
            for bd, amount in bill_days.get(r.key, [])
        )

    for r in items:
        if r.cadence == "monthly":
            y, m = start.year, start.month
            while True:
                d = _last_working_day(y, m) if r.day == 31 else working_day(_month_day(y, m, r.day))
                if d > end:
                    break
                if d >= start and not near_bill(r, d):
                    events.append(
                        Event(d, r.amount_cents, r.label, r.category, f"recurring:{r.key}")
                    )
                y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        else:
            step = 7 if r.cadence == "weekly" else 14
            d = (r.anchor or start) + timedelta(days=step)
            while d <= end:
                if d >= start and not near_bill(r, d):
                    events.append(
                        Event(d, r.amount_cents, r.label, r.category, f"recurring:{r.key}")
                    )
                d += timedelta(days=step)
    return events


# --- 3. Cypriot calendar rules ---------------------------------------------------------
def thirteenth_salary(items: list[Recurring], start: date, end: date) -> list[Event]:
    payroll = next((r for r in items if r.category == "payroll"), None)
    if not payroll:
        return []
    events = []
    for year in {start.year, end.year}:
        d = working_day(date(year, 12, 18))
        if start <= d <= end:
            events.append(
                Event(
                    d,
                    payroll.amount_cents,
                    "13th salary (Cyprus custom)",
                    "payroll_13th",
                    "rule:13th-salary",
                )
            )
    return events


def estimate_vat(
    history: list[Transaction],
    revenue_forecast: dict[date, int],
    vat_calendar: list[dict],
    start: date,
    end: date,
) -> tuple[list[Event], dict | None]:
    revenue_cats = ("card_sales", "cash_deposit", "customer_receipt")

    def revenue_between(a: date, b: date) -> int:
        actual = sum(
            t.amount_cents
            for t in history
            if a <= t.posting_date <= b and categorise(t) in revenue_cats
        )
        forecast = sum(v for d, v in revenue_forecast.items() if a <= d <= b)
        return actual + forecast

    rates = []
    for p in vat_calendar:
        due = date.fromisoformat(p["due"])
        paid = [
            t for t in history if categorise(t) == "vat" and abs((t.posting_date - due).days) <= 5
        ]
        if paid:
            rev = revenue_between(date.fromisoformat(p["start"]), date.fromisoformat(p["end"]))
            if rev > 0:
                rates.append(-paid[0].amount_cents / rev)
    rate = statistics.median(rates) if rates else 0.05

    for p in vat_calendar:
        due = date.fromisoformat(p["due"])
        if start <= due <= end:
            revenue = revenue_between(date.fromisoformat(p["start"]), date.fromisoformat(p["end"]))
            amount = int(revenue * rate)
            info = {
                "period": p["period"],
                "due": due.isoformat(),
                "amount_cents": amount,
                "effective_rate": round(rate, 4),
                "revenue_cents": revenue,
            }
            return [
                Event(due, -amount, f"VAT return {p['period']}", "vat", f"vat:{p['period']}")
            ], info
    return [], None


# --- 4./5. Receivables and bills ------------------------------------------------------
def customer_delays(invoices: list[Invoice]) -> dict[str, int]:
    delays: dict[str, list[int]] = defaultdict(list)
    for inv in invoices:
        if inv.status == InvoiceStatus.PAID and inv.paid_date and inv.customer_id:
            delays[inv.customer_id].append((inv.paid_date - inv.due_date).days)
    return {k: max(0, int(statistics.median(v))) for k, v in delays.items()}


def receivable_events(
    invoices: list[Invoice], start: date, end: date, adj: Adjustments
) -> tuple[list[Event], int]:
    delays = customer_delays(invoices)
    events, at_risk = [], 0
    for inv in invoices:
        if inv.status == InvoiceStatus.OPEN:
            d = max(start, inv.due_date + timedelta(days=delays.get(inv.customer_id or "", 0)))
            if inv.invoice_id in adj.collections:  # the owner knows when it will be paid
                d = max(start, adj.collections[inv.invoice_id])
            else:
                d = working_day(d)
            if d <= end:
                events.append(
                    Event(
                        d,
                        inv.amount_cents,
                        f"{inv.customer_name}, invoice {inv.number}",
                        "receivable",
                        f"invoice:{inv.invoice_id}",
                    )
                )
        elif inv.status == InvoiceStatus.OVERDUE:
            expected = adj.collections.get(inv.invoice_id)
            if expected and expected <= end:
                events.append(
                    Event(
                        max(start, expected),
                        inv.amount_cents,
                        f"{inv.customer_name}, invoice {inv.number} (chased)",
                        "receivable",
                        f"invoice:{inv.invoice_id}",
                    )
                )
            else:
                at_risk += inv.amount_cents
    return events, at_risk


def bill_events(bills: list[Bill], start: date, end: date, adj: Adjustments) -> list[Event]:
    events = []
    for b in bills:
        d = max(start, adj.bill_dates.get(b.bill_id, b.due_date))
        if d <= end:
            events.append(
                Event(
                    d,
                    -b.amount_cents,
                    f"{b.supplier_name}: {b.description}",
                    "bill",
                    f"bill:{b.bill_id}",
                )
            )
    return events


# --- Assemble ----------------------------------------------------------------------
def build_forecast(
    *,
    today: date,
    opening_balance_cents: int,
    history: list[Transaction],
    invoices: list[Invoice],
    bills: list[Bill],
    vat_calendar: list[dict],
    adjustments: Adjustments | None = None,
    horizon_days: int = HORIZON_DAYS,
    imported: bool = False,
) -> Forecast:
    """`imported`: the history is an uploaded statement with no invoices behind it, so no bakery
    seasonality, and other money in is projected from its recent average."""
    adj = adjustments or Adjustments()
    start, end = today, today + timedelta(days=horizon_days - 1)

    card = forecast_card_sales(history, start, horizon_days, FLAT_SEASON if imported else None)
    ratio = cash_ratio(history)
    revenue_by_day: dict[date, int] = {}
    events: list[Event] = []
    week_card = 0
    for i, sale in enumerate(card):
        day = start + timedelta(days=i)
        sale = int(sale * adj.revenue_uplift.get(day, 1.0))
        settle = day + timedelta(days=1)
        if settle <= end:
            events.append(Event(settle, sale, "Card sales", "card_sales", "forecast"))
            revenue_by_day[settle] = revenue_by_day.get(settle, 0) + sale
        week_card += sale
        if day.weekday() == 0 and i > 0:
            cash = int(week_card * ratio)
            events.append(Event(day, cash, "Cash deposit", "cash_deposit", "forecast"))
            revenue_by_day[day] = revenue_by_day.get(day, 0) + cash
            week_card = 0

    if imported:
        events += other_income_events(history, start, end)
    recurring = detect_recurring(history, today)
    events += project_recurring(recurring, start, end, bills)
    events += thirteenth_salary(recurring, start, end)
    rec_events, at_risk = receivable_events(invoices, start, end, adj)
    events += rec_events
    # Receipts for already-issued invoices are not new sales, so they stay out of the VAT base.
    events += bill_events(bills, start, end, adj)
    vat_events, vat_info = estimate_vat(history, revenue_by_day, vat_calendar, start, end)
    events += vat_events
    for d, cents, label, cat in adj.extra:
        if start <= d <= end:
            events.append(Event(d, cents, label, cat, f"plan:{cat}"))

    events.sort(key=lambda e: (e.date, -e.amount_cents))
    by_day: dict[date, list[Event]] = defaultdict(list)
    for e in events:
        by_day[e.date].append(e)

    balance = opening_balance_cents
    points = []
    lowest, lowest_date, first_negative = balance, start, None
    for i in range(horizon_days):
        day = start + timedelta(days=i)
        inflow = sum(e.amount_cents for e in by_day[day] if e.amount_cents > 0)
        outflow = sum(e.amount_cents for e in by_day[day] if e.amount_cents < 0)
        balance += inflow + outflow
        points.append(
            {
                "date": day.isoformat(),
                "balance_cents": balance,
                "inflow_cents": inflow,
                "outflow_cents": outflow,
            }
        )
        if balance < lowest:
            lowest, lowest_date = balance, day
        if balance < 0 and first_negative is None:
            first_negative = day

    return Forecast(
        start=start,
        opening_balance_cents=opening_balance_cents,
        points=points,
        events=events,
        lowest_balance_cents=lowest,
        lowest_date=lowest_date,
        first_negative_date=first_negative,
        vat=vat_info,
        at_risk_cents=at_risk,
    )
