# ruff: noqa: E501  (bilingual prose templates)
"""The growth plan maths. Pure functions over the account history: no database, no I/O.

Baseline: the business's average monthly net operating cash over the last six months, with sales
scaled by the scenario's seasonality (`SEASON`) and the Cypriot 13th salary in December. Each lever
adds extra cash per month; the equipment loan's repayments come off. Extra sales count only at the
business's own margin (after ingredients and card fees, both measured from its history), so the
gains are cash, not turnover.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel

from app.agents.text import MONTHS_EL, MONTHS_EN, eur
from app.demo.scenario import SEASON
from app.forecast.engine import categorise
from app.growth.counter import Spot, counter_months
from app.integrations.bank.base import Transaction
from app.integrations.jinius.base import Bill
from app.routers.financing import add_months, schedule
from app.routers.reports import SALES, card_sales_by_day, weekday_averages

LeverId = Literal["oven", "marketplace", "suppliers", "counter"]
LEVERS: tuple[LeverId, ...] = ("oven", "marketplace", "suppliers")  # the core package
# Optional levers, off unless the owner switches them on (they never change the default plan).
ALL_LEVERS: tuple[LeverId, ...] = (*LEVERS, "counter")

# Indicative product terms and default assumptions (all editable or documented in the response).
OVEN_PRICE_CENTS = 650_000
OVEN_UPLIFT_PCT = 8.0
OVEN_LIVE_DAY = 15  # delivered and baking from the 15th of the first month
ELECTRICITY_SAVING_CENTS = 8_500  # a month
OVEN_SERVICE_SUPPLIER = "Kition Oven Services"
EQUIPMENT_APR = 0.069
EQUIPMENT_TERM = 48
MARKETPLACE_MONTH_CENTS = 90_000  # extra sales a month
HISTORY_DAYS = 182
DAYS_PER_MONTH = 365.25 / 12
PAYBACK_HORIZON = 120  # months searched for the payback point


# --- Response models -----------------------------------------------------------------------
class Lever(BaseModel):
    id: LeverId
    included: bool
    title: str
    title_el: str
    detail: str
    detail_el: str
    product: str
    product_el: str
    investment_cents: int
    gain_year_cents: int  # extra cash in the first 12 months
    month_cents: list[int]  # the same, month by month
    assumptions: dict[str, float | int | str | bool | None]
    source: Literal["estimate", "offers", "unavailable"]


class Loan(BaseModel):
    product: str
    product_el: str
    amount_cents: int
    apr: float
    term_months: int
    monthly_cents: int
    total_interest_cents: int
    payout_date: date | None
    first_repayment_date: date | None


class Summary(BaseModel):
    gain_year_cents: int
    repayments_year_cents: int
    net_year_cents: int
    coverage: float | None  # gain / repayments, 1 decimal; None without a loan
    payback_months: int | None  # months until the extra cash has repaid the investment


class WinWinItem(BaseModel):
    id: str  # net_year | bridge | oven | supplies | interest | lending | marketplace | deposits
    label: str
    label_el: str
    value_cents: int


class WinWin(BaseModel):
    business: list[WinWinItem]
    bank: list[WinWinItem]


class Baseline(BaseModel):
    """How the baseline was worked out, so the page can explain it."""

    avg_net_month_cents: int
    avg_sales_month_cents: int
    peak_share_pct: float  # share of a week's sales made on Friday and Saturday
    margin_pct: float  # what's left of an extra euro of sales after ingredients and card fees
    thirteenth_salary_cents: int


class CounterLocation(BaseModel):
    """A spot for the optional second counter: where it is from city open data, what it adds."""

    id: str
    name: str
    name_el: str
    when: str
    when_el: str
    place: str  # as published in Nicosia Municipality open data (Greek)
    lat: float | None
    lon: float | None
    url: str | None
    fitout_cents: int
    sales_year_cents: int  # extra sales in year 1
    gain_year_cents: int  # extra cash in year 1 (at the margin, after pitch fee and staffing)
    selected: bool


class GrowthPlan(BaseModel):
    today: date
    months: list[str]
    baseline_month_cents: list[int]
    with_plan_month_cents: list[int]
    repayments_month_cents: list[int]
    levers: list[Lever]
    loan: Loan
    summary: Summary
    win_win: WinWin
    baseline: Baseline
    headline: str
    headline_el: str
    disclaimer: str
    disclaimer_el: str
    # Optional levers that are switched off (shown so the owner can turn them on), and the spots
    # the second counter could go, from city data.
    optional_levers: list[Lever] = []
    counter_locations: list[CounterLocation] = []
    city_source: dict[str, str | bool] | None = None


# --- Inputs --------------------------------------------------------------------------------
@dataclass(frozen=True)
class Assumptions:
    oven_uplift_pct: float = OVEN_UPLIFT_PCT
    marketplace_month_cents: int = MARKETPLACE_MONTH_CENTS
    include_oven: bool = True
    include_marketplace: bool = True
    include_suppliers: bool = True
    include_counter: bool = False  # optional lever: off by default
    counter_location: str = ""  # "" = the default spot


@dataclass(frozen=True)
class SupplierSavings:
    available: bool
    year_cents: int  # yearly saving, already without anything the oven makes redundant
    items: int = 0
    excluded_oven_cents: int = 0  # oven-service savings left out because the new oven ends them


@dataclass(frozen=True)
class Bridge:
    """The existing working-capital offer for the February gap (unchanged by this plan)."""

    amount_cents: int
    interest_cents: int


@dataclass(frozen=True)
class HistoryStats:
    avg_net_month: float
    avg_sales_month: float
    avg_season: float
    peak_share: float
    margin: float
    payroll_month: float


def first_of_next_month(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def month_key(d: date) -> str:
    return d.strftime("%Y-%m")


def history_stats(history: list[Transaction], today: date) -> HistoryStats:
    start = today - timedelta(days=HISTORY_DAYS)
    window = [t for t in history if start <= t.posting_date < today]
    months = HISTORY_DAYS / DAYS_PER_MONTH
    cat = {t.transaction_id: categorise(t) for t in window}
    net = sum(t.amount_cents for t in window if cat[t.transaction_id] != "payroll_13th")
    sales = sum(
        t.amount_cents for t in window if cat[t.transaction_id] in SALES and t.amount_cents > 0
    )
    supplies = -sum(t.amount_cents for t in window if cat[t.transaction_id] == "supplier")
    card = sum(t.amount_cents for t in window if cat[t.transaction_id] == "card_sales")
    fees = -sum(t.amount_cents for t in window if cat[t.transaction_id] == "fees")
    payroll = -sum(t.amount_cents for t in window if cat[t.transaction_id] == "payroll")
    days = [start + timedelta(days=i) for i in range(HISTORY_DAYS)]
    avg_season = sum(SEASON[d.month] for d in days) / len(days)

    weekdays = weekday_averages(card_sales_by_day(window))
    week = sum(w.average_cents for w in weekdays)
    peak = (weekdays[4].average_cents + weekdays[5].average_cents) / week if week else 0.0
    margin = 1 - (supplies / sales if sales else 0.0) - (fees / card if card else 0.0)
    return HistoryStats(
        avg_net_month=net / months,
        avg_sales_month=sales / months,
        avg_season=avg_season,
        peak_share=peak,
        margin=max(0.0, min(1.0, margin)),
        payroll_month=payroll / months,
    )


def baseline_month(stats: HistoryStats, month_start: date) -> int:
    seasonal = stats.avg_sales_month * (SEASON[month_start.month] / stats.avg_season - 1)
    thirteenth = stats.payroll_month if month_start.month == 12 else 0
    return round(stats.avg_net_month + seasonal - thirteenth)


def _sales(stats: HistoryStats, month_start: date) -> float:
    return stats.avg_sales_month * SEASON[month_start.month] / stats.avg_season


# --- Levers --------------------------------------------------------------------------------
def oven_months(
    stats: HistoryStats, starts: list[date], uplift_pct: float, service: Bill | None
) -> list[int]:
    live = starts[0].replace(day=OVEN_LIVE_DAY)
    # The quarterly service already booked for the old oven is still paid; the next ones aren't.
    service_dates = (
        [add_months(service.due_date, 3 * k) for k in range(1, len(starts) // 3 + 2)]
        if service
        else []
    )
    out = []
    for ms in starts:
        dim = calendar.monthrange(ms.year, ms.month)[1]
        share = 1.0 if ms > live else (dim - live.day + 1) / dim if ms.month == live.month else 0.0
        peak = 1.0 if ms.month == 12 else stats.peak_share
        uplift = _sales(stats, ms) * peak * uplift_pct / 100 * stats.margin * share
        saved = sum(
            service.amount_cents
            for d in service_dates
            if service and (d.year, d.month) == (ms.year, ms.month)
        )
        out.append(round(uplift + ELECTRICITY_SAVING_CENTS * share) + saved)
    return out


def marketplace_months(stats: HistoryStats, starts: list[date], sales_cents: int) -> list[int]:
    return [0 if i == 0 else round(sales_cents * stats.margin) for i in range(len(starts))]


def supplier_months(starts: list[date], year_cents: int) -> list[int]:
    # Spread exactly: month i (from month 2) gets its share of the yearly figure.
    return [
        0
        if i == 0
        else round(year_cents * (((i - 1) % 12) + 1) / 12) - round(year_cents * ((i - 1) % 12) / 12)
        for i in range(len(starts))
    ]


def _pct(x: float) -> float:
    return round(x * 100, 1)


MONTHS_EL_ACC = ["Ιανουάριο", "Φεβρουάριο", "Μάρτιο", "Απρίλιο", "Μάιο", "Ιούνιο", "Ιούλιο",
                 "Αύγουστο", "Σεπτέμβριο", "Οκτώβριο", "Νοέμβριο", "Δεκέμβριο"]  # fmt: skip


def _from_month(d: date, lang: str) -> str:
    """'from January 2027' / 'από τον Ιανουάριο του 2027'."""
    if lang == "el":
        return f"από τον {MONTHS_EL_ACC[d.month - 1]} του {d.year}"
    return f"from {MONTHS_EN[d.month - 1]} {d.year}"


def build_plan(
    *,
    today: date,
    history: list[Transaction],
    bills: list[Bill],
    assumptions: Assumptions,
    savings: SupplierSavings,
    bridge: Bridge | None,
    counter_spots: list[Spot] | None = None,
) -> GrowthPlan:
    stats = history_stats(history, today)
    month1 = first_of_next_month(today)
    starts = [add_months(month1, i) for i in range(PAYBACK_HORIZON)]
    window = starts[:12]
    service = next(
        (
            b
            for b in sorted(bills, key=lambda b: b.due_date)
            if b.supplier_name == OVEN_SERVICE_SUPPLIER
        ),
        None,
    )
    uplift = max(0.0, min(30.0, assumptions.oven_uplift_pct))
    mkt = max(0, assumptions.marketplace_month_cents)

    series: dict[LeverId, list[int]] = {
        "oven": oven_months(stats, starts, uplift, service),
        "marketplace": marketplace_months(stats, starts, mkt),
        "suppliers": supplier_months(starts, savings.year_cents if savings.available else 0),
    }
    included: dict[LeverId, bool] = {
        "oven": assumptions.include_oven,
        "marketplace": assumptions.include_marketplace,
        "suppliers": assumptions.include_suppliers,
    }

    # Optional: a second counter at a high-footfall spot (city data). Off unless switched on.
    spot: Spot | None = None
    locations: list[CounterLocation] = []
    counter_sales: list[int] = []
    if counter_spots:
        wanted = assumptions.counter_location or counter_spots[0].id
        spot = next((s for s in counter_spots if s.id == wanted), counter_spots[0])
        for s in counter_spots:
            cash, sales = counter_months(s, starts, stats.margin)
            if s.id == spot.id:
                series["counter"], counter_sales = cash, sales
            locations.append(
                CounterLocation(
                    id=s.id,
                    name=s.name,
                    name_el=s.name_el,
                    when=s.when,
                    when_el=s.when_el,
                    place=s.place,
                    lat=s.lat,
                    lon=s.lon,
                    url=s.url,
                    fitout_cents=s.fitout_cents,
                    sales_year_cents=sum(sales[:12]),
                    gain_year_cents=sum(cash[:12]),
                    selected=s.id == spot.id,
                )
            )
        included["counter"] = assumptions.include_counter
    fitout = spot.fitout_cents if spot and included.get("counter") else 0

    # Equipment loan: paid out when the oven arrives, monthly repayments from a month later.
    # The counter's fit-out goes on the same loan (or on its own, with the same terms).
    amount = (OVEN_PRICE_CENTS if included["oven"] else 0) + fitout
    payout = month1.replace(day=OVEN_LIVE_DAY)
    rows = schedule(amount, EQUIPMENT_APR, EQUIPMENT_TERM, payout) if amount else []
    repayments = [
        sum(r.payment_cents for r in rows if (r.date.year, r.date.month) == (ms.year, ms.month))
        for ms in window
    ]
    loan = Loan(
        product="BoC equipment loan",
        product_el="Δάνειο εξοπλισμού Τράπεζας Κύπρου",
        amount_cents=amount,
        apr=EQUIPMENT_APR,
        term_months=EQUIPMENT_TERM,
        monthly_cents=rows[0].payment_cents if rows else 0,
        total_interest_cents=sum(r.interest_cents for r in rows),
        payout_date=payout if rows else None,
        first_repayment_date=rows[0].date if rows else None,
    )

    baseline = [baseline_month(stats, ms) for ms in window]
    gains = [sum(series[k][i] for k in series if included.get(k)) for i in range(len(starts))]
    with_plan = [baseline[i] + gains[i] - repayments[i] for i in range(12)]
    gain_year = sum(gains[:12])
    repay_year = sum(repayments)
    net_year = gain_year - repay_year

    # Payback of the oven on its own gains (the other levers don't need the loan); without the
    # oven, of the counter's fit-out on the counter's own gains.
    def _payback(gains_of: list[int], cost: int) -> int | None:
        total = 0
        for i, g in enumerate(gains_of, start=1):
            total += g
            if total >= cost:
                return i
        return None

    payback = None
    if included["oven"]:
        payback = _payback(series["oven"], OVEN_PRICE_CENTS)
    elif fitout:
        payback = _payback(series["counter"], fitout)
    coverage = round(gain_year / repay_year, 1) if repay_year else None

    margin_pct = _pct(stats.margin)
    peak_pct = _pct(stats.peak_share)
    from_month = window[1]
    service_cents = service.amount_cents if service else 0
    levers = [
        Lever(
            id="oven",
            included=included["oven"],
            title="New energy-efficient deck oven",
            title_el="Νέος ενεργειακά αποδοτικός φούρνος",
            detail=(
                f"Your Fridays, Saturdays and December are limited by what the oven can bake. A bigger, "
                f"efficient deck oven lets you sell {uplift:g}% more on those days, uses about "
                f"{eur(ELECTRICITY_SAVING_CENTS)} less electricity a month and, under warranty, ends the "
                f"{eur(service_cents)} quarterly service bills from {OVEN_SERVICE_SUPPLIER}. "
                f"Baking from {payout.day} {MONTHS_EN[payout.month - 1]}."
            ),
            detail_el=(
                f"Τις Παρασκευές, τα Σάββατα και τον Δεκέμβριο ο φούρνος σας δεν προλαβαίνει. Ένας "
                f"μεγαλύτερος, αποδοτικός φούρνος σάς επιτρέπει να πουλάτε {uplift:g}% περισσότερα αυτές "
                f"τις μέρες, καίει περίπου {eur(ELECTRICITY_SAVING_CENTS, 'el')} λιγότερο ρεύμα τον μήνα "
                f"και, με την εγγύηση, σταματούν τα τριμηνιαία σέρβις των {eur(service_cents, 'el')} από "
                f"την {OVEN_SERVICE_SUPPLIER}. Ψήνει από τις {payout.day} {MONTHS_EL[payout.month - 1]}."
            ),
            product=f"BoC equipment loan, {EQUIPMENT_TERM} months, {EQUIPMENT_APR * 100:.1f}% APR (indicative)",
            product_el=(
                f"Δάνειο εξοπλισμού Τράπεζας Κύπρου, {EQUIPMENT_TERM} μήνες, "
                f"{EQUIPMENT_APR * 100:.1f}% ΣΕΠΕ (ενδεικτικά)".replace(".", ",")
            ),
            investment_cents=OVEN_PRICE_CENTS,
            gain_year_cents=sum(series["oven"][:12]),
            month_cents=series["oven"][:12],
            assumptions={
                "uplift_pct": uplift,
                "peak_share_pct": peak_pct,
                "margin_pct": margin_pct,
                "electricity_month_cents": ELECTRICITY_SAVING_CENTS,
                "service_quarter_cents": service_cents,
                "service_supplier": OVEN_SERVICE_SUPPLIER,
                "live_from": payout.isoformat(),
            },
            source="estimate",
        ),
        Lever(
            id="marketplace",
            included=included["marketplace"],
            title="Sell on Jinius Marketplace",
            title_el="Πωλήσεις στο Jinius Marketplace",
            detail=(
                f"Office catering trays and Christmas boxes for offices and hotels, through your own "
                f"Jinius Marketplace shop. Your business customers (an office, a school, a hotel, a café) "
                f"already buy from you. {eur(mkt)} a month in extra sales {_from_month(from_month, 'en')}, "
                f"counted at your {margin_pct:g}% margin."
            ),
            detail_el=(
                f"Δίσκοι catering για γραφεία και χριστουγεννιάτικα κουτιά για γραφεία και ξενοδοχεία, "
                f"από το δικό σας κατάστημα στο Jinius Marketplace. Οι επαγγελματίες πελάτες σας (ένα "
                f"γραφείο, ένα σχολείο, ένα ξενοδοχείο, ένα καφέ) ήδη αγοράζουν από εσάς. "
                f"{eur(mkt, 'el')} τον μήνα επιπλέον πωλήσεις {_from_month(from_month, 'el')}, "
                f"με το περιθώριο κέρδους σας ({str(margin_pct).replace('.', ',')}%)."
            ),
            product="Jinius Marketplace shop, paid through Jinius/JCC",
            product_el="Κατάστημα στο Jinius Marketplace, πληρωμές μέσω Jinius/JCC",
            investment_cents=0,
            gain_year_cents=sum(series["marketplace"][:12]),
            month_cents=series["marketplace"][:12],
            assumptions={
                "sales_month_cents": mkt,
                "margin_pct": margin_pct,
                "from_month": month_key(from_month),
            },
            source="estimate",
        ),
        Lever(
            id="suppliers",
            included=included["suppliers"],
            title="Buy smarter through Jinius Tenders",
            title_el="Καλύτερες αγορές μέσω Jinius Tenders",
            detail=(
                f"Same-quality suppliers found through Jinius Tenders save {eur(savings.year_cents)} a year "
                f"on what you already buy, {_from_month(from_month, 'en')}."
                if savings.available
                else "Supplier comparison isn't available yet, so this counts as €0 for now."
            ),
            detail_el=(
                f"Προμηθευτές ίδιας ποιότητας μέσω Jinius Tenders εξοικονομούν {eur(savings.year_cents, 'el')} "
                f"τον χρόνο σε όσα ήδη αγοράζετε, {_from_month(from_month, 'el')}."
                if savings.available
                else "Η σύγκριση προμηθευτών δεν είναι ακόμη διαθέσιμη, οπότε προς το παρόν μετρά 0 €."
            ),
            product="Jinius Tenders",
            product_el="Jinius Tenders",
            investment_cents=0,
            gain_year_cents=sum(series["suppliers"][:12]),
            month_cents=series["suppliers"][:12],
            assumptions={
                "saving_year_cents": savings.year_cents,
                "items": savings.items,
                "excluded_oven_service_cents": savings.excluded_oven_cents,
                "from_month": month_key(from_month),
                "available": savings.available,
            },
            source="offers" if savings.available else "unavailable",
        ),
    ]

    optional: list[Lever] = []
    if spot is not None:
        on = bool(included.get("counter"))
        loan_note = (
            (
                "on the same Bank of Cyprus equipment loan as the oven",
                "στο ίδιο δάνειο εξοπλισμού της Τράπεζας Κύπρου με τον φούρνο",
            )
            if included["oven"]
            else (
                "on a Bank of Cyprus equipment loan with the same terms",
                "με δάνειο εξοπλισμού της Τράπεζας Κύπρου, με τους ίδιους όρους",
            )
        )
        counter_cash = series["counter"]
        counter_lever = Lever(
            id="counter",
            included=on,
            title="Second counter at a high-footfall spot",
            title_el="Δεύτερος πάγκος σε σημείο με πολλή κίνηση",
            detail=(
                f"{spot.name} ({spot.when[:1].lower() + spot.when[1:]}): about {eur(sum(counter_sales[:12]))} of extra sales "
                f"{_from_month(from_month, 'en')}, counted at your {margin_pct:g}% margin after the pitch fee "
                f"and staffing. The {eur(spot.fitout_cents)} fit-out goes {loan_note[0]}. Where it is and when "
                f"it trades come from Nicosia Municipality open data; footfall on event days from the city's "
                f"footfall index."
            ),
            detail_el=(
                f"{spot.name_el} ({spot.when_el[:1].lower() + spot.when_el[1:]}): περίπου {eur(sum(counter_sales[:12]), 'el')} επιπλέον "
                f"πωλήσεις {_from_month(from_month, 'el')}, με το περιθώριο κέρδους σας "
                f"({str(margin_pct).replace('.', ',')}%), μετά το τέλος θέσης και το προσωπικό. Η διαμόρφωση των "
                f"{eur(spot.fitout_cents, 'el')} μπαίνει {loan_note[1]}. Το σημείο και οι μέρες λειτουργίας "
                f"προέρχονται από τα ανοικτά δεδομένα του Δήμου Λευκωσίας· η κίνηση τις μέρες εκδηλώσεων από τον "
                f"δείκτη κίνησης της πόλης."
            ),
            product=(
                "Same BoC equipment loan as the oven (fit-out added)"
                if included["oven"]
                else f"BoC equipment loan, {EQUIPMENT_TERM} months, {EQUIPMENT_APR * 100:.1f}% APR (indicative)"
            ),
            product_el=(
                "Το ίδιο δάνειο εξοπλισμού ΤΚ με τον φούρνο (μαζί η διαμόρφωση)"
                if included["oven"]
                else (
                    f"Δάνειο εξοπλισμού Τράπεζας Κύπρου, {EQUIPMENT_TERM} μήνες, "
                    f"{EQUIPMENT_APR * 100:.1f}% ΣΕΠΕ (ενδεικτικά)".replace(".", ",")
                )
            ),
            investment_cents=spot.fitout_cents,
            gain_year_cents=sum(counter_cash[:12]),
            month_cents=counter_cash[:12],
            assumptions={
                "location": spot.id,
                "place": spot.place,
                "days": spot.days,
                "passers_per_day": spot.passers_per_day,
                "capture_rate": spot.capture_rate,
                "ticket_cents": spot.ticket_cents,
                "pitch_month_cents": spot.pitch_month_cents,
                "staff_day_cents": spot.staff_day_cents,
                "sales_year_cents": sum(counter_sales[:12]),
                "margin_pct": margin_pct,
                "from_month": month_key(from_month),
                "source": "Nicosia Municipality open data (data.gov.cy, CC BY 4.0) + sample footfall",
            },
            source="estimate",
        )
        (levers if on else optional).append(counter_lever)

    mkt_year = 11 * mkt if included["marketplace"] else 0
    business = []
    bank = []
    business.append(
        WinWinItem(
            id="net_year",
            label="Extra cash in year 1, after repayments",
            label_el="Επιπλέον μετρητά τον 1ο χρόνο, μετά τις δόσεις",
            value_cents=net_year,
        )
    )
    if bridge and bridge.amount_cents:
        business.append(
            WinWinItem(
                id="bridge",
                label="No February shortfall: the working-capital loan covers it",
                label_el="Κανένα έλλειμμα τον Φεβρουάριο: το καλύπτει το δάνειο κεφαλαίου κίνησης",
                value_cents=bridge.amount_cents,
            )
        )
    if included["oven"]:
        business.append(
            WinWinItem(
                id="oven",
                label="A new, efficient oven of your own",
                label_el="Ένας νέος, αποδοτικός φούρνος, δικός σας",
                value_cents=OVEN_PRICE_CENTS,
            )
        )
    if included.get("counter") and spot is not None:
        business.append(
            WinWinItem(
                id="counter",
                label=f"A second counter: {spot.name}",
                label_el=f"Δεύτερος πάγκος: {spot.name_el}",
                value_cents=spot.fitout_cents,
            )
        )
    if included["suppliers"] and savings.year_cents:
        business.append(
            WinWinItem(
                id="supplies",
                label="Cheaper supplies a year, same quality",
                label_el="Φθηνότερες προμήθειες τον χρόνο, ίδια ποιότητα",
                value_cents=savings.year_cents,
            )
        )

    interest = loan.total_interest_cents + (bridge.interest_cents if bridge else 0)
    lending = amount + (bridge.amount_cents if bridge else 0)
    if interest:
        bank.append(
            WinWinItem(
                id="interest",
                label="Interest income over the loans' terms (equipment and working capital)",
                label_el="Έσοδα από τόκους σε όλη τη διάρκεια των δανείων (εξοπλισμός και κεφάλαιο κίνησης)",
                value_cents=interest,
            )
        )
    if lending:
        bank.append(
            WinWinItem(
                id="lending",
                label=(
                    f"New lending, with repayments covered {coverage:g}× by the extra cash"
                    if coverage
                    else "New lending"
                ),
                label_el=(
                    f"Νέα δάνεια, με δόσεις που καλύπτονται {f'{coverage:g}'.replace('.', ',')} φορές από τα επιπλέον μετρητά"
                    if coverage
                    else "Νέα δάνεια"
                ),
                value_cents=lending,
            )
        )
    if mkt_year:
        bank.append(
            WinWinItem(
                id="marketplace",
                label="New Jinius merchant: marketplace payments in year 1",
                label_el="Νέος έμπορος στο Jinius: πληρωμές μέσω marketplace τον 1ο χρόνο",
                value_cents=mkt_year,
            )
        )
    if net_year > 0:
        bank.append(
            WinWinItem(
                id="deposits",
                label="Extra deposits kept at Bank of Cyprus in year 1",
                label_el="Επιπλέον καταθέσεις που μένουν στην Τράπεζα Κύπρου τον 1ο χρόνο",
                value_cents=net_year,
            )
        )

    if net_year > 0 and included["oven"] and payback and payback <= EQUIPMENT_TERM:
        # The oven's own payback, and the plan's net: never credit the oven with the other steps.
        headline = (
            f"The oven pays for itself in {payback} months. With the steps you picked, you keep "
            f"{eur(net_year)} a year more after repayments."
        )
        headline_el = (
            f"Ο φούρνος αποπληρώνει τον εαυτό του σε {payback} μήνες. Με τα βήματα που επιλέξατε "
            f"κρατάτε {eur(net_year, 'el')} τον χρόνο παραπάνω μετά τις δόσεις."
        )
    elif net_year > 0:
        headline = f"The plan adds {eur(net_year)} a year to your cash."
        headline_el = f"Το πλάνο προσθέτει {eur(net_year, 'el')} τον χρόνο στα μετρητά σας."
    elif any(included.values()):
        headline = f"With these assumptions the plan doesn't pay for itself in year 1 ({eur(net_year)} after repayments)."
        headline_el = f"Με αυτές τις παραδοχές το πλάνο δεν αποπληρώνεται τον 1ο χρόνο ({eur(net_year, 'el')} μετά τις δόσεις)."
    else:
        headline = "Pick at least one step to see what it does."
        headline_el = "Επιλέξτε τουλάχιστον ένα βήμα για να δείτε τι αλλάζει."

    return GrowthPlan(
        today=today,
        months=[month_key(ms) for ms in window],
        baseline_month_cents=baseline,
        with_plan_month_cents=with_plan,
        repayments_month_cents=repayments,
        levers=levers,
        loan=loan,
        summary=Summary(
            gain_year_cents=gain_year,
            repayments_year_cents=repay_year,
            net_year_cents=net_year,
            coverage=coverage,
            payback_months=payback,
        ),
        win_win=WinWin(business=business, bank=bank),
        baseline=Baseline(
            avg_net_month_cents=round(stats.avg_net_month),
            avg_sales_month_cents=round(stats.avg_sales_month),
            peak_share_pct=peak_pct,
            margin_pct=margin_pct,
            thirteenth_salary_cents=round(stats.payroll_month),
        ),
        headline=headline,
        headline_el=headline_el,
        disclaimer=(
            "Estimates from your own account history and the assumptions above; extra sales count only at "
            "your margin. Loan terms are indicative and the lending decision is made by Bank of Cyprus. "
            "The working-capital loan for February is separate and unchanged."
        ),
        disclaimer_el=(
            "Εκτιμήσεις από το ιστορικό του λογαριασμού σας και τις παραπάνω παραδοχές· οι επιπλέον πωλήσεις "
            "μετρούν μόνο με το περιθώριο κέρδους σας. Οι όροι των δανείων είναι ενδεικτικοί και την απόφαση "
            "δανειοδότησης την παίρνει η Τράπεζα Κύπρου. Το δάνειο κεφαλαίου κίνησης για τον Φεβρουάριο είναι "
            "ξεχωριστό και δεν αλλάζει."
        ),
        optional_levers=optional,
        counter_locations=locations,
        city_source=_city_source() if spot is not None else None,
    )


def _city_source() -> dict[str, str | bool]:
    from app.signals import nicosia_open_data as od

    src = od.source("squares")
    return {k: v for k, v in src.items() if isinstance(v, str | bool)}
