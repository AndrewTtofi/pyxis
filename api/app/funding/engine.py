# ruff: noqa: E501  (bilingual prose templates)
"""Cash or loan? and Can I hire? The pure maths: no database, no I/O (service.py gathers facts).

Everything is worked out on one 12-month cash path, the same one the growth overview uses: the
live daily forecast for the first 90 days (with the owner's plan and what-ifs), then month by month
from the business's own history and seasonality (`app/growth/path.extend`).

Pay cash: the purchase leaves the account on its date. Borrow: the Bank of Cyprus loan pays the
purchase and the repayments come off monthly. Either way the purchase's own gains (the oven's extra
sales and savings, from the growth plan) count the same, so the comparison is only about the money.

What the kept cash can do, in order of what it is worth:
- hire an extra employee: the earliest month the hire's ramp-up fits without the balance going
  under the safety floor (see `hire_*`); paying cash often pushes that month later;
- keep the buffer for the squeeze: a deeper shortfall would need a bigger bridge loan, and its
  interest counts against paying cash;
- take a Jinius order that needs ingredients up front (only if it fits with one option and not
  the other);
- otherwise, a Bank of Cyprus fixed deposit.

Net result = (cash at year end with the loan − what is still owed on it) − (cash at year end
paying cash). Pyxis recommends the loan only when that is positive, i.e. when the kept cash earns
more than the loan costs; otherwise it recommends paying cash.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel

from app.agents.text import MONTHS_EL, MONTHS_EN, eur
from app.demo.scenario import SEASON
from app.growth.path import _fraction_through, extend
from app.growth.plan import OVEN_UPLIFT_PCT, HistoryStats
from app.routers.financing import ScheduleRow, add_months, round_up, schedule

# --- Cyprus employer costs (indicative, 2026; the accountant confirms) ---------------------
EMPLOYER_RATES: dict[str, float] = {
    "social_insurance": 0.088,  # Social Insurance Fund, employer share
    "gesy": 0.029,  # GeSY (national health system), employer share
    "social_cohesion": 0.02,  # Social Cohesion Fund
    "redundancy": 0.012,  # Redundancy Fund
    "training": 0.005,  # HRDA (industrial training)
}
EMPLOYER_RATE = sum(EMPLOYER_RATES.values())
# A second baker: with the new oven there is room to bake more on the busiest days; without it the
# old oven is already full on Fridays and Saturdays, so the extra hands only help on weekdays.
BAKER_PEAK_PCT = (
    17.0  # extra sales on Fridays, Saturdays (and every December day) with the new oven
)
BAKER_WEEKDAY_PCT = 6.0  # extra sales on the other days (early bake, trays for offices)
RAMP_FIRST_MONTH = 0.5  # the first month is training
RECRUIT_DAYS = 28  # time to advertise and hire
SALARY_STEP = 1_000  # salaries in whole €10
CY_MIN_WAGE_CENTS = 108_800  # Cyprus national minimum wage from 1 January 2026 (indicative)
MIN_ADVANTAGE_CENTS = 10_000  # under €100 a year a loan isn't worth the paperwork
HIRE_PAYBACK_HORIZON = 24  # months searched for the hire's payback


Option = Literal["cash", "loan"]
UseId = Literal["hire", "buffer", "jinius", "deposit"]


# --- Facts ---------------------------------------------------------------------------------
@dataclass
class PathFacts:
    """The cash path without the purchase (gathered by service.py)."""

    today: date
    daily: dict[date, int]  # the live daily forecast, today .. horizon_end
    horizon_end: date
    months: list[str]  # the 12 months of the window, "YYYY-MM"
    baseline_month_cents: list[int]  # operating cash a month after the horizon (growth plan)
    extra: list[tuple[date, int]]  # money already booked beyond the horizon
    floor_cents: int  # the safety floor: max(owner's buffer, €1,000)
    fixed_month_cents: int  # one month of fixed costs (staff, rent, utilities): the safety net
    stats: HistoryStats
    headcount: int
    payroll_month_cents: int  # today's monthly payroll (the BoC group payment)
    entry_salary_cents: int = 0  # the smallest salary on that payroll


@dataclass
class Purchase:
    key: str  # "oven" | "custom"
    label: str
    label_el: str
    amount_cents: int
    on: date
    gains_month_cents: list[int]  # its own extra cash a month (12), same for cash or loan
    oven: bool = False  # bakes more: the second baker can sell more on peak days


@dataclass
class LoanTerms:
    product: str
    product_el: str
    apr: float
    term_months: int
    grade: str | None = None
    submittable: bool = True


@dataclass
class JiniusOrder:
    id: str
    title: str
    title_el: str
    margin_cents: int
    flows: list[tuple[date, int]]  # ingredients out, payments in


@dataclass
class Rates:
    deposit_apr: float  # BoC 12-month fixed deposit (indicative)
    bridge_apr: float
    bridge_term: int


# --- Response models -----------------------------------------------------------------------
class PathPoint(BaseModel):
    date: date
    cash_cents: int  # pay cash
    loan_cents: int  # borrow and keep your cash working
    source: Literal["forecast", "estimate"]


class Use(BaseModel):
    id: UseId
    title: str
    title_el: str
    detail: str
    detail_el: str
    value_cents: int  # what it is worth over the 12 months, against paying cash
    possible_cash: bool
    possible_loan: bool
    best: bool = False


class OptionOut(BaseModel):
    id: Option
    title: str
    title_el: str
    lowest_cents: int
    lowest_date: date
    year_end_cents: int  # cash in the account at the end of the 12 months
    owed_cents: int  # still owed on the loan then
    months_under_safety: int  # months whose lowest point is under one month of fixed costs
    hire_month: str | None  # "YYYY-MM": the earliest month a second employee fits
    blocks: list[str]
    blocks_el: list[str]


class LoanOut(BaseModel):
    product: str
    product_el: str
    amount_cents: int
    apr: float
    term_months: int
    monthly_cents: int
    total_interest_cents: int
    interest_year_cents: int  # interest paid in the 12 months
    first_payment: date
    grade: str | None
    submittable: bool


class Comparison(BaseModel):
    today: date
    purchase: dict
    recommendation: Option
    headline: str
    headline_el: str
    reason: str
    reason_el: str
    for_you: str
    for_you_el: str
    for_bank: str
    for_bank_el: str
    net_vs_cash_cents: int  # loan option minus cash option, after what is still owed
    bank_interest_cents: int  # interest Bank of Cyprus earns over the loan's life
    cash: OptionOut
    loan: OptionOut
    loan_terms: LoanOut
    uses: list[Use]
    best_use: UseId | None
    hire: HirePlan | None
    path: list[PathPoint]
    floor_cents: int
    fixed_month_cents: int
    pre_approve_href: str
    disclaimer: str
    disclaimer_el: str


class HireCost(BaseModel):
    salary_month_cents: int  # gross
    employer_month_cents: int  # social insurance, GeSY, cohesion, redundancy, training
    employer_rates: dict[str, float]
    thirteenth_cents: int  # the 13th salary (plus contributions), paid in December, pro rata
    month_cents: int  # a normal month: salary + employer contributions
    year_cents: int  # a full year: 13 salaries + contributions


class HireMonth(BaseModel):
    month: str
    cost_cents: int
    gain_cents: int
    net_cents: int


class HirePlan(BaseModel):
    role: str
    role_el: str
    cost: HireCost
    with_oven: bool
    peak_pct: float  # extra Friday/Saturday sales the hire makes possible
    weekday_pct: float
    oven_peak_pct: float  # the oven alone (growth plan)
    combined_peak_pct: float  # oven + baker
    gain_month_cents: int  # extra cash a normal month, at the business's margin
    start: date | None  # the earliest month it fits (with the option the comparison picked)
    payback_month: str | None  # "YYYY-MM" the hire has paid for itself, ramp-up included
    payback_months: int | None
    cash_needed_cents: int  # the most the hire costs before it pays for itself
    year_net_cents: int  # its first full year: gains minus cost
    months: list[HireMonth]
    pays_for_itself: bool
    payroll_now_cents: int
    payroll_after_cents: int
    headline: str
    headline_el: str
    detail: str
    detail_el: str
    product: dict | None  # a BoC working-capital line, when cash is short
    staff_invite_href: str | None
    payroll_href: str
    disclaimer: str
    disclaimer_el: str


Comparison.model_rebuild()


# --- Path maths ----------------------------------------------------------------------------
def month_starts(months: list[str]) -> list[date]:
    return [date(int(m[:4]), int(m[5:]), 1) for m in months]


def month_end(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def eval_dates(f: PathFacts) -> list[date]:
    """Every day of the daily forecast, then each month-end to the end of the window."""
    days = [d for d in sorted(f.daily) if d > f.today]
    ends = [month_end(s) for s in month_starts(f.months)]
    return days + [e for e in ends if e > f.horizon_end]


def base_path(f: PathFacts, dates: list[date]) -> list[int]:
    return [
        extend(f.daily, f.horizon_end, f.months, f.baseline_month_cents, f.extra, d) for d in dates
    ]


def spread(months: list[str], series: list[int], d: date) -> int:
    """A monthly series, accrued through each month (as the growth overview does)."""
    return round(sum(n * _fraction_through(m, d) for m, n in zip(months, series, strict=True)))


def dated(events: list[tuple[date, int]], d: date) -> int:
    return sum(c for on, c in events if on <= d)


def add(
    f: PathFacts,
    dates: list[date],
    path: list[int],
    events: list[tuple[date, int]] = (),  # type: ignore[assignment]
    monthly: list[int] | None = None,
) -> list[int]:
    return [
        p + dated(list(events), d) + (spread(f.months, monthly, d) if monthly else 0)
        for p, d in zip(path, dates, strict=True)
    ]


def lowest(dates: list[date], path: list[int], start: date | None = None) -> tuple[int, date]:
    pairs = [(p, d) for p, d in zip(path, dates, strict=True) if start is None or d >= start]
    p, d = min(pairs, key=lambda x: (x[0], x[1]))
    return p, d


def months_under(f: PathFacts, dates: list[date], path: list[int], level: int) -> int:
    lows: dict[str, int] = {}
    for p, d in zip(path, dates, strict=True):
        k = d.strftime("%Y-%m")
        lows[k] = min(lows.get(k, p), p)
    return sum(1 for m in f.months if m in lows and lows[m] < level)


def loan_rows(amount: int, terms: LoanTerms, payout: date) -> list[ScheduleRow]:
    return schedule(amount, terms.apr, terms.term_months, payout)


def owed_at(rows: list[ScheduleRow], amount: int, d: date) -> int:
    paid = [r for r in rows if r.date <= d]
    return paid[-1].balance_cents if paid else amount


# --- Hiring --------------------------------------------------------------------------------
def default_salary(f: PathFacts) -> int:
    """A new baker starts at your team's entry pay: the smallest line of the payroll the bank sees
    (never under the Cyprus minimum wage), in whole €10."""
    entry = max(f.entry_salary_cents or 0, CY_MIN_WAGE_CENTS)
    return int(-(-entry // SALARY_STEP) * SALARY_STEP)


def hire_cost(salary: int) -> HireCost:
    employer = round(salary * EMPLOYER_RATE)
    month = salary + employer
    return HireCost(
        salary_month_cents=salary,
        employer_month_cents=employer,
        employer_rates=EMPLOYER_RATES,
        thirteenth_cents=month,
        month_cents=month,
        year_cents=13 * month,
    )


def _sales(stats: HistoryStats, ms: date) -> float:
    return stats.avg_sales_month * SEASON[ms.month] / stats.avg_season


def hire_uplift(stats: HistoryStats, ms: date, with_oven: bool) -> float:
    """Extra cash a month from a second baker (at the business's own margin)."""
    peak = 1.0 if ms.month == 12 else stats.peak_share
    peak_pct = BAKER_PEAK_PCT if with_oven else 0.0
    share = peak * peak_pct + (1 - peak) * BAKER_WEEKDAY_PCT
    return _sales(stats, ms) * share / 100 * stats.margin


def hire_series(
    stats: HistoryStats, starts: list[date], start_idx: int, salary: int, oven_live: date | None
) -> list[tuple[int, int]]:
    """(cost, gain) per month from `starts`; nothing before the hire starts."""
    c = hire_cost(salary)
    out = []
    for i, ms in enumerate(starts):
        if i < start_idx:
            out.append((0, 0))
            continue
        cost = c.month_cents
        if ms.month == 12:  # the 13th salary, pro rata for the months worked this year
            worked = sum(1 for s in starts[start_idx : i + 1] if s.year == ms.year)
            cost += round(c.month_cents * worked / 12)
        ramp = RAMP_FIRST_MONTH if i == start_idx else 1.0
        with_oven = oven_live is not None and ms >= oven_live.replace(day=1)
        out.append((cost, round(hire_uplift(stats, ms, with_oven) * ramp)))
    return out


def hire_net(series: list[tuple[int, int]]) -> list[int]:
    return [g - c for c, g in series]


def payback(nets: list[int], start_idx: int) -> tuple[int | None, int]:
    """Months from the start until the hire has paid for itself, and the most it cost before."""
    total, worst = 0, 0
    for i, n in enumerate(nets[start_idx:], start=1):
        total += n
        worst = min(worst, total)
        if total >= 0 and i > 1:
            return i, -worst
    return None, -worst


def earliest_hire(
    f: PathFacts,
    dates: list[date],
    path: list[int],
    starts: list[date],
    salary: int,
    oven_live: date | None,
) -> int | None:
    """The first month (index into the window) a hire fits: from its first day to the end of the
    window, the balance with the hire's costs and gains never goes under the safety floor."""
    first = f.today + timedelta(days=RECRUIT_DAYS)
    for k, ms in enumerate(starts):
        if ms < first:
            continue
        nets = hire_net(hire_series(f.stats, starts, k, salary, oven_live))
        with_hire = add(f, dates, path, monthly=nets)
        low, _ = lowest(dates, with_hire, start=ms)
        if low >= f.floor_cents:
            return k
    return None


# --- Words ---------------------------------------------------------------------------------
def month_words(m: str | date, lang: str) -> str:
    d = m if isinstance(m, date) else date(int(m[:4]), int(m[5:]), 1)
    return (
        f"{MONTHS_EL[d.month - 1]} {d.year}"
        if lang == "el"
        else f"{MONTHS_EN[d.month - 1]} {d.year}"
    )


MONTHS_EL_ACC = ["Ιανουάριο", "Φεβρουάριο", "Μάρτιο", "Απρίλιο", "Μάιο", "Ιούνιο", "Ιούλιο",
                 "Αύγουστο", "Σεπτέμβριο", "Οκτώβριο", "Νοέμβριο", "Δεκέμβριο"]  # fmt: skip


def in_month(m: str | date, lang: str) -> str:
    """'in March' / 'τον Μάρτιο'."""
    d = m if isinstance(m, date) else date(int(m[:4]), int(m[5:]), 1)
    return f"τον {MONTHS_EL_ACC[d.month - 1]}" if lang == "el" else f"in {MONTHS_EN[d.month - 1]}"


def pct(x: float, lang: str = "en") -> str:
    s = f"{x:g}%"
    return s.replace(".", ",") if lang == "el" else s


# --- The comparison ------------------------------------------------------------------------
def compare(
    f: PathFacts,
    purchase: Purchase,
    terms: LoanTerms,
    rates: Rates,
    *,
    salary: int | None = None,
    jinius: JiniusOrder | None = None,
    pre_approve_href: str = "/loans",
    staff_invite_href: str | None = None,
    payroll_href: str = "/banking",
) -> Comparison:
    dates = eval_dates(f)
    starts = month_starts(f.months)
    base = base_path(f, dates)
    amount = purchase.amount_cents
    oven_live = purchase.on if purchase.oven else None
    window_end = month_end(starts[-1])

    # Pay cash vs borrow, before any use of the kept cash.
    cash0 = add(f, dates, base, [(purchase.on, -amount)], purchase.gains_month_cents)
    rows = loan_rows(amount, terms, purchase.on)
    repay = [(r.date, -r.payment_cents) for r in rows]
    loan0 = add(f, dates, base, repay, purchase.gains_month_cents)
    monthly = rows[0].payment_cents
    interest_year = sum(r.interest_cents for r in rows if r.date <= window_end)
    owed = owed_at(rows, amount, window_end)

    # Use 1: hire an extra employee, as early as it fits.
    salary = salary or default_salary(f)
    k_cash = earliest_hire(f, dates, cash0, starts, salary, oven_live)
    k_loan = earliest_hire(f, dates, loan0, starts, salary, oven_live)
    # Is the hire worth it at all? Its first full year (gains minus every cost) must be positive.
    k_ref = k_loan if k_loan is not None else k_cash
    year_starts = [add_months(starts[0], i) for i in range(12 + HIRE_PAYBACK_HORIZON)]
    ref_idx = 0 if k_ref is None else k_ref
    full = hire_net(hire_series(f.stats, year_starts, ref_idx, salary, oven_live))
    hire_worth = sum(full[ref_idx : ref_idx + 12]) > 0

    def hire_nets(k: int | None) -> list[int] | None:
        if k is None or not hire_worth:
            return None
        return hire_net(hire_series(f.stats, starts, k, salary, oven_live))

    nets_cash, nets_loan = hire_nets(k_cash), hire_nets(k_loan)
    cash1 = add(f, dates, cash0, monthly=nets_cash) if nets_cash else cash0
    loan1 = add(f, dates, loan0, monthly=nets_loan) if nets_loan else loan0
    hire_value = (sum(nets_loan) if nets_loan else 0) - (sum(nets_cash) if nets_cash else 0)

    # Use 2: keep the buffer for the squeeze. A deeper shortfall paying cash needs a bigger
    # bridge; its interest in the window is what keeping the cash saves.
    short_cash = max(0, -lowest(dates, cash1)[0])
    short_loan = max(0, -lowest(dates, loan1)[0])
    extra_short = max(0, short_cash - short_loan)
    bridge_cost = 0
    if extra_short:
        low_date = lowest(dates, cash1)[1]
        b_rows = schedule(
            round_up(extra_short), rates.bridge_apr, rates.bridge_term, low_date - timedelta(days=7)
        )
        bridge_cost = sum(r.interest_cents for r in b_rows if r.date <= window_end)

    # Use 3: a Jinius order that needs ingredients up front (only if it fits one way and not the other).
    jinius_value = 0
    j_cash = j_loan = False
    if jinius:

        def fits(path: list[int]) -> bool:
            with_order = add(f, dates, path, jinius.flows)
            return lowest(dates, with_order)[0] >= min(f.floor_cents, lowest(dates, path)[0])

        j_cash, j_loan = fits(cash1), fits(loan1)
        if j_loan and not j_cash:
            jinius_value = jinius.margin_cents
            loan1 = add(f, dates, loan1, jinius.flows)

    # Use 4: otherwise the kept cash earns deposit interest at Bank of Cyprus.
    months_after = sum(1 for s in starts if s > purchase.on)
    deposit_value = round(amount * rates.deposit_apr * months_after / 12)
    uses_cash_for_something = bool(nets_loan and hire_value > 0) or jinius_value > 0
    deposit_used = not uses_cash_for_something
    if deposit_used:
        loan1 = add(f, dates, loan1, [(window_end, deposit_value)])

    cash_end = cash1[-1]
    loan_end = loan1[-1]
    # Paying cash also pays the bigger bridge's interest (the chart shows the deeper dip as it is).
    net = loan_end - owed - (cash_end - bridge_cost)
    # Honest: borrow only when the kept cash earns clearly more than the loan costs.
    recommend: Option = "loan" if net >= MIN_ADVANTAGE_CENTS and terms.submittable else "cash"

    cash_low, loan_low = lowest(dates, cash1)[0], lowest(dates, loan1)[0]

    def option_out(oid: Option, path: list[int], k: int | None) -> OptionOut:
        low, low_d = lowest(dates, path)
        under = months_under(f, dates, path, f.fixed_month_cents)
        blocks, blocks_el = [], []
        if (
            oid == "cash"
            and hire_worth
            and (k_cash is None or (k_loan is not None and k_cash > k_loan))
        ):
            if k_cash is None:
                blocks.append("You couldn't afford to hire a second baker this year.")
                blocks_el.append("Δεν θα μπορούσατε να προσλάβετε δεύτερο αρτοποιό φέτος.")
            else:
                blocks.append(
                    f"You couldn't afford to hire a second baker until {month_words(starts[k_cash], 'en')}."
                )
                blocks_el.append(
                    f"Δεν θα μπορούσατε να προσλάβετε δεύτερο αρτοποιό πριν από τον {MONTHS_EL_ACC[starts[k_cash].month - 1]} {starts[k_cash].year}."
                )
        if under:
            blocks.append(
                f"Your safety net would be under 1 month of fixed costs for {under} month{'s' if under != 1 else ''}."
            )
            blocks_el.append(
                f"Το απόθεμα ασφαλείας σας θα ήταν κάτω από 1 μήνα σταθερών εξόδων για {under} {'μήνες' if under != 1 else 'μήνα'}."
            )
        other_low = loan_low if oid == "cash" else cash_low
        if low < 0 and low < other_low:
            blocks.append(
                f"You would be {eur(-low)} short on {low_d.day} {MONTHS_EN[low_d.month - 1]}."
            )
            blocks_el.append(
                f"Θα σας έλειπαν {eur(-low, 'el')} στις {low_d.day} {MONTHS_EL[low_d.month - 1]}."
            )
        if oid == "cash" and bridge_cost:
            blocks.append(
                f"Covering that would need a bigger bridge loan: {eur(bridge_cost)} more interest."
            )
            blocks_el.append(
                f"Για να καλυφθεί θα χρειαζόταν μεγαλύτερο δάνειο-γέφυρα: {eur(bridge_cost, 'el')} επιπλέον τόκοι."
            )
        return OptionOut(
            id=oid,
            title="Pay cash"
            if oid == "cash"
            else "Borrow from Bank of Cyprus, keep your cash working",
            title_el="Πληρωμή μετρητοίς"
            if oid == "cash"
            else "Δάνειο από την Τράπεζα Κύπρου: τα μετρητά σας δουλεύουν",
            lowest_cents=low,
            lowest_date=low_d,
            year_end_cents=path[-1],
            owed_cents=owed if oid == "loan" else 0,
            months_under_safety=under,
            hire_month=starts[k].strftime("%Y-%m") if (k is not None and hire_worth) else None,
            blocks=blocks,
            blocks_el=blocks_el,
        )

    cash_out = option_out("cash", cash1, k_cash)
    loan_out = option_out("loan", loan1, k_loan)

    # The uses, in plain words.
    uses: list[Use] = []
    if hire_worth:
        if k_loan is not None and k_cash != k_loan:
            d_en = (
                f"Borrowing keeps enough cash to hire a second baker {in_month(starts[k_loan], 'en')}"
                + (
                    f", not {in_month(starts[k_cash], 'en')}"
                    if k_cash is not None
                    else ", which paying cash wouldn't allow this year"
                )
                + f": {eur(max(0, hire_value))} more by year end."
            )
            d_el = (
                f"Με το δάνειο σάς μένουν αρκετά μετρητά για να προσλάβετε δεύτερο αρτοποιό {in_month(starts[k_loan], 'el')}"
                + (
                    f" αντί {in_month(starts[k_cash], 'el')}"
                    if k_cash is not None
                    else ", κάτι που με μετρητά δεν θα γινόταν φέτος"
                )
                + f": {eur(max(0, hire_value), 'el')} περισσότερα ως το τέλος του χρόνου."
            )
        elif k_loan is not None:
            d_en = f"You could hire a second baker {in_month(starts[k_loan], 'en')} either way, so this doesn't change the choice."
            d_el = f"Μπορείτε να προσλάβετε δεύτερο αρτοποιό {in_month(starts[k_loan], 'el')} με οποιονδήποτε τρόπο, άρα δεν αλλάζει την επιλογή."
        else:
            d_en = "A second baker doesn't fit this year either way: the cash isn't there yet."
            d_el = (
                "Δεύτερος αρτοποιός δεν χωρά φέτος με κανέναν τρόπο: τα μετρητά δεν φτάνουν ακόμα."
            )
        uses.append(
            Use(
                id="hire",
                title="Hire a second baker",
                title_el="Πρόσληψη δεύτερου αρτοποιού",
                detail=d_en,
                detail_el=d_el,
                value_cents=max(0, hire_value),
                possible_cash=k_cash is not None,
                possible_loan=k_loan is not None,
            )
        )
    else:
        uses.append(
            Use(
                id="hire",
                title="Hire a second baker",
                title_el="Πρόσληψη δεύτερου αρτοποιού",
                detail="A second baker wouldn't cover their cost in the first year with today's sales.",
                detail_el="Ένας δεύτερος αρτοποιός δεν θα έβγαζε το κόστος του τον πρώτο χρόνο με τις σημερινές πωλήσεις.",
                value_cents=0,
                possible_cash=False,
                possible_loan=False,
            )
        )
    uses.append(
        Use(
            id="buffer",
            title="Keep the buffer for the squeeze",
            title_el="Απόθεμα για τη στενότητα",
            detail=(
                f"Paying cash makes the low point {eur(extra_short)} deeper; the bigger bridge loan would cost {eur(bridge_cost)} in interest."
                if extra_short
                else "The squeeze is the same either way, so this doesn't change the choice."
            ),
            detail_el=(
                f"Με μετρητά το χαμηλότερο σημείο βαθαίνει κατά {eur(extra_short, 'el')}· το μεγαλύτερο δάνειο-γέφυρα θα κόστιζε {eur(bridge_cost, 'el')} σε τόκους."
                if extra_short
                else "Η στενότητα είναι ίδια με κάθε τρόπο, άρα δεν αλλάζει την επιλογή."
            ),
            value_cents=bridge_cost,
            possible_cash=not extra_short,
            possible_loan=True,
        )
    )
    if jinius:
        uses.append(
            Use(
                id="jinius",
                title=f"Take the Jinius order: {jinius.title}",
                title_el=f"Η παραγγελία Jinius: {jinius.title_el}",
                detail=(
                    f"Its ingredients are paid up front; only borrowing leaves room for them: {eur(jinius.margin_cents)} margin."
                    if jinius_value
                    else "It fits either way, so it doesn't change the choice."
                ),
                detail_el=(
                    f"Οι πρώτες ύλες πληρώνονται από πριν· χωρούν μόνο με το δάνειο: {eur(jinius.margin_cents, 'el')} κέρδος."
                    if jinius_value
                    else "Χωρά με κάθε τρόπο, άρα δεν αλλάζει την επιλογή."
                ),
                value_cents=jinius_value,
                possible_cash=j_cash,
                possible_loan=j_loan,
            )
        )
    uses.append(
        Use(
            id="deposit",
            title="Put it in a Bank of Cyprus fixed deposit",
            title_el="Προθεσμιακή κατάθεση στην Τράπεζα Κύπρου",
            detail=f"{eur(amount)} at {pct(round(rates.deposit_apr * 100, 2))} for {months_after} months earns {eur(deposit_value)}, less than the loan's {eur(interest_year)} interest in the same months.",
            detail_el=f"{eur(amount, 'el')} με {pct(round(rates.deposit_apr * 100, 2), 'el')} για {months_after} μήνες αποδίδουν {eur(deposit_value, 'el')}, λιγότερα από τους τόκους του δανείου ({eur(interest_year, 'el')}) τους ίδιους μήνες.",
            value_cents=deposit_value,
            possible_cash=False,
            possible_loan=True,
        )
    )
    best = max((u for u in uses if u.value_cents > 0), key=lambda u: u.value_cents, default=None)
    if best is not None:
        best.best = True

    bank_interest = sum(r.interest_cents for r in rows)
    hire = hire_plan(
        f, salary=salary, with_oven=purchase.oven, oven_live=oven_live,
        start_idx=k_loan if recommend == "loan" else k_cash, starts=starts,
        cash_short=k_loan is None,  # short even when the oven is financed: a working-capital line
        staff_invite_href=staff_invite_href, payroll_href=payroll_href,
    )  # fmt: skip

    what = purchase.label.lower() if purchase.key != "oven" else "the oven"
    what_el = purchase.label_el.lower() if purchase.key != "oven" else "τον φούρνο"
    if recommend == "loan":
        reason_bits = []
        reason_bits_el = []
        if hire_worth and k_loan is not None and k_cash != k_loan:
            reason_bits.append(f"you can hire a second baker {in_month(starts[k_loan], 'en')}")
            reason_bits_el.append(
                f"μπορείτε να προσλάβετε δεύτερο αρτοποιό {in_month(starts[k_loan], 'el')}"
            )
        if bridge_cost:
            reason_bits.append("your February buffer stays")
            reason_bits_el.append("μένει το απόθεμα για τον Φεβρουάριο")
        if jinius_value:
            reason_bits.append("you can take the Jinius order")
            reason_bits_el.append("μπορείτε να πάρετε την παραγγελία του Jinius")
        if not reason_bits:
            reason_bits.append("the kept cash earns more than the loan costs")
            reason_bits_el.append(
                "τα μετρητά που κρατάτε αποδίδουν περισσότερα από όσο κοστίζει το δάνειο"
            )
        headline = f"I'd finance {what} and keep your cash working: {eur(net)} more by year end, even after the loan's interest."
        headline_el = f"Θα πρότεινα δάνειο για {what_el} και τα μετρητά σας να δουλεύουν: {eur(net, 'el')} περισσότερα ως το τέλος του χρόνου, ακόμη και μετά τους τόκους."
        reason = f"With the Bank of Cyprus loan you pay {eur(monthly)} a month, and {' and '.join(reason_bits)}."
        reason_el = f"Με το δάνειο της Τράπεζας Κύπρου πληρώνετε {eur(monthly, 'el')} τον μήνα και {' και '.join(reason_bits_el)}."
    else:
        headline = f"I'd pay cash for {what}: the loan would cost more than the kept cash can earn."
        headline_el = f"Θα πλήρωνα {what_el} μετρητοίς: το δάνειο θα κόστιζε περισσότερα από όσα μπορούν να αποδώσουν τα μετρητά."
        if not terms.submittable:
            reason = "The bank would be unlikely to approve this loan now, so paying cash (after the free fixes) is the safer way."
            reason_el = "Η τράπεζα δύσκολα θα ενέκρινε αυτό το δάνειο τώρα, οπότε η πληρωμή με μετρητά (μετά τις δωρεάν κινήσεις) είναι η ασφαλέστερη λύση."
        else:
            reason = f"Borrowing would leave you {eur(-net)} worse off by year end: the best use of the kept cash earns less than the loan's interest."
            reason_el = f"Με δάνειο θα είχατε {eur(-net, 'el')} λιγότερα ως το τέλος του χρόνου: η καλύτερη χρήση των μετρητών αποδίδει λιγότερο από τους τόκους."

    for_you = f"You keep {eur(net)} more." if net > 0 else f"Paying cash saves you {eur(-net)}."
    for_you_el = (
        f"Κρατάτε {eur(net, 'el')} περισσότερα."
        if net > 0
        else f"Με μετρητά γλιτώνετε {eur(-net, 'el')}."
    )
    for_bank = (
        f"Bank of Cyprus earns {eur(bank_interest)} interest over {terms.term_months} months."
        if recommend == "loan"
        else "Bank of Cyprus keeps your deposits and payments; no loan needed."
    )
    for_bank_el = (
        f"Η Τράπεζα Κύπρου κερδίζει {eur(bank_interest, 'el')} τόκους σε {terms.term_months} μήνες."
        if recommend == "loan"
        else "Η Τράπεζα Κύπρου κρατά τις καταθέσεις και τις πληρωμές σας· δεν χρειάζεται δάνειο."
    )

    points = [
        PathPoint(
            date=f.today,
            cash_cents=f.daily.get(f.today, base[0]),
            loan_cents=f.daily.get(f.today, base[0]),
            source="forecast",
        )
    ]
    keep = {month_end(s) for s in starts} | {cash_out.lowest_date, loan_out.lowest_date}
    for d, c, ln in zip(dates, cash1, loan1, strict=True):
        if d in keep:
            points.append(
                PathPoint(
                    date=d,
                    cash_cents=c,
                    loan_cents=ln,
                    source="forecast" if d <= f.horizon_end else "estimate",
                )
            )

    return Comparison(
        today=f.today,
        purchase={"key": purchase.key, "label": purchase.label, "label_el": purchase.label_el,
                  "amount_cents": amount, "date": purchase.on.isoformat(),
                  "gains_year_cents": sum(purchase.gains_month_cents)},
        recommendation=recommend,
        headline=headline, headline_el=headline_el, reason=reason, reason_el=reason_el,
        for_you=for_you, for_you_el=for_you_el, for_bank=for_bank, for_bank_el=for_bank_el,
        net_vs_cash_cents=net,
        bank_interest_cents=bank_interest,
        cash=cash_out, loan=loan_out,
        loan_terms=LoanOut(product=terms.product, product_el=terms.product_el, amount_cents=amount,
                           apr=terms.apr, term_months=terms.term_months, monthly_cents=monthly,
                           total_interest_cents=bank_interest, interest_year_cents=interest_year,
                           first_payment=rows[0].date, grade=terms.grade, submittable=terms.submittable),
        uses=uses,
        best_use=best.id if best else None,
        hire=hire,
        path=points,
        floor_cents=f.floor_cents,
        fixed_month_cents=f.fixed_month_cents,
        pre_approve_href=pre_approve_href,
        disclaimer=("Estimates from your own account history; extra sales count only at your margin. Loan terms are "
                    "indicative and Bank of Cyprus makes the lending decision. Employer costs are indicative 2026 "
                    "Cyprus rates: check them with your accountant."),
        disclaimer_el=("Εκτιμήσεις από το ιστορικό του λογαριασμού σας· οι επιπλέον πωλήσεις μετρούν μόνο με το περιθώριο "
                       "κέρδους σας. Οι όροι του δανείου είναι ενδεικτικοί και την απόφαση την παίρνει η Τράπεζα Κύπρου. "
                       "Οι εργοδοτικές εισφορές είναι ενδεικτικές (Κύπρος, 2026): επιβεβαιώστε τες με τον λογιστή σας."),
    )  # fmt: skip


# --- The hiring planner --------------------------------------------------------------------
def hire_plan(
    f: PathFacts,
    *,
    salary: int,
    with_oven: bool,
    oven_live: date | None,
    start_idx: int | None,
    starts: list[date],
    cash_short: bool,
    staff_invite_href: str | None,
    payroll_href: str,
    oven_peak_pct: float = OVEN_UPLIFT_PCT,
    role: tuple[str, str] = ("Baker", "Αρτοποιός"),
) -> HirePlan:
    c = hire_cost(salary)
    idx = start_idx if start_idx is not None else 0
    # Months for the payback search: from the window's first month, long enough to pay back.
    long_starts = [add_months(starts[0], i) for i in range(len(starts) + HIRE_PAYBACK_HORIZON)]
    series = hire_series(f.stats, long_starts, idx, salary, oven_live if with_oven else None)
    nets = hire_net(series)
    pb, needed = payback(nets, idx)
    year_net = sum(nets[idx : idx + 12])
    normal = long_starts[idx + 2] if idx + 2 < len(long_starts) else long_starts[idx]
    gain_month = round(hire_uplift(f.stats, normal, with_oven))
    months = [
        HireMonth(
            month=long_starts[i].strftime("%Y-%m"),
            cost_cents=series[i][0],
            gain_cents=series[i][1],
            net_cents=nets[i],
        )
        for i in range(len(starts))
    ]
    pays = year_net > 0
    combined = oven_peak_pct + BAKER_PEAK_PCT if with_oven else oven_peak_pct
    start = long_starts[idx] if start_idx is not None else None
    pb_month = long_starts[idx + pb - 1].strftime("%Y-%m") if pb else None

    if start_idx is None:
        headline = "Not yet: a second baker doesn't fit your cash this year."
        headline_el = "Όχι ακόμα: δεύτερος αρτοποιός δεν χωρά στα μετρητά σας φέτος."
    elif pays:
        headline = f"Yes, from {month_words(start, 'en')}: a second baker covers their cost in {pb} months."
        headline_el = f"Ναι, από τον {MONTHS_EL_ACC[start.month - 1]} του {start.year}: ένας δεύτερος αρτοποιός βγάζει το κόστος του σε {pb} μήνες."
    else:
        headline = "A second baker wouldn't cover their cost in the first year with today's sales."
        headline_el = "Ένας δεύτερος αρτοποιός δεν θα έβγαζε το κόστος του τον πρώτο χρόνο με τις σημερινές πωλήσεις."
    if with_oven:
        detail = (
            f"With the new oven and a second baker you can bake {pct(combined)} more on Fridays and Saturdays "
            f"(the oven alone: {pct(oven_peak_pct)}), and {pct(BAKER_WEEKDAY_PCT)} more on other days. "
            f"The cost is {eur(c.month_cents)} a month with social insurance, plus the 13th salary in December."
        )
        detail_el = (
            f"Με τον νέο φούρνο και δεύτερο αρτοποιό ψήνετε {pct(combined, 'el')} περισσότερα τις Παρασκευές και τα "
            f"Σάββατα (μόνο ο φούρνος: {pct(oven_peak_pct, 'el')}) και {pct(BAKER_WEEKDAY_PCT, 'el')} περισσότερα τις "
            f"άλλες μέρες. Κοστίζει {eur(c.month_cents, 'el')} τον μήνα με τις κοινωνικές ασφαλίσεις, συν τον 13ο μισθό τον Δεκέμβριο."
        )
    else:
        detail = (
            f"Without a bigger oven, Fridays and Saturdays are already full, so a second baker adds "
            f"{pct(BAKER_WEEKDAY_PCT)} on the other days only. The cost is {eur(c.month_cents)} a month with social insurance."
        )
        detail_el = (
            f"Χωρίς μεγαλύτερο φούρνο οι Παρασκευές και τα Σάββατα είναι ήδη γεμάτα, οπότε ένας δεύτερος αρτοποιός "
            f"προσθέτει {pct(BAKER_WEEKDAY_PCT, 'el')} μόνο τις άλλες μέρες. Κοστίζει {eur(c.month_cents, 'el')} τον μήνα με τις κοινωνικές ασφαλίσεις."
        )
    product = None
    if cash_short and pays and needed:
        from app.routers.financing import WORKING_CAPITAL_LINE_APR, WORKING_CAPITAL_LINE_TERM

        line = round_up(needed)
        product = {
            "product": f"Bank of Cyprus working-capital line, {WORKING_CAPITAL_LINE_TERM} months (indicative)",
            "product_el": f"Γραμμή κεφαλαίου κίνησης Τράπεζας Κύπρου, {WORKING_CAPITAL_LINE_TERM} μήνες (ενδεικτικά)",
            "amount_cents": line,
            "apr": WORKING_CAPITAL_LINE_APR,
            "why": "Cash is short for the first months of the hire: put the oven on an equipment loan instead of your cash, and a working-capital line covers those months.",
            "why_el": "Τα μετρητά δεν φτάνουν για τους πρώτους μήνες της πρόσληψης: βάλτε τον φούρνο σε δάνειο εξοπλισμού αντί για τα μετρητά σας, και μια γραμμή κεφαλαίου κίνησης καλύπτει αυτούς τους μήνες.",
        }
    return HirePlan(
        role=role[0], role_el=role[1], cost=c, with_oven=with_oven,
        peak_pct=BAKER_PEAK_PCT if with_oven else 0.0, weekday_pct=BAKER_WEEKDAY_PCT,
        oven_peak_pct=oven_peak_pct, combined_peak_pct=combined, gain_month_cents=gain_month,
        start=start, payback_month=pb_month, payback_months=pb, cash_needed_cents=needed,
        year_net_cents=year_net, months=months, pays_for_itself=pays,
        payroll_now_cents=f.payroll_month_cents, payroll_after_cents=f.payroll_month_cents + salary,
        headline=headline, headline_el=headline_el, detail=detail, detail_el=detail_el,
        product=product, staff_invite_href=staff_invite_href, payroll_href=payroll_href,
        disclaimer=("Indicative 2026 Cyprus employer costs: social insurance 8.8%, GeSY 2.9%, Social Cohesion Fund 2%, "
                    "Redundancy Fund 1.2%, training 0.5%, and a 13th salary. Check with your accountant."),
        disclaimer_el=("Ενδεικτικές εργοδοτικές εισφορές Κύπρου 2026: κοινωνικές ασφαλίσεις 8,8%, ΓεΣΥ 2,9%, Ταμείο Κοινωνικής "
                       "Συνοχής 2%, Ταμείο Πλεονασμού 1,2%, κατάρτιση 0,5%, και 13ος μισθός. Επιβεβαιώστε με τον λογιστή σας."),
    )  # fmt: skip
