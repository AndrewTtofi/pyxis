""" "Can I afford it?": a stateless check of one purchase against the live 90-day forecast.

The owner names a purchase, an amount and when (one payment, or N monthly instalments).
We run the forecast exactly as the rest of the app sees it (Tameio's approved plan plus the
owner's what-ifs), add the purchase as extra outflows, and compare. Nothing is saved: the
"Add to my cash flow" button on the page uses POST /cashflow/what-ifs for that.

Verdict, judged from the first payment onwards (earlier days are not affected):
- yes: the balance stays at or above the floor (the owner's cash buffer, at least €1,000);
- tight: it stays at or above zero but dips below the floor;
- no: it drops below zero (a new shortfall, or a deeper one).

Adding outflows only shifts the balance path down from each payment date, so alternatives
(a later date, a split, a smaller amount) are searched on the current path directly; the
main answer is a real forecast run.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.text import day, eur
from app.db import get_db
from app.forecast import service
from app.forecast.engine import HORIZON_DAYS, Event, Forecast
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.models import BusinessProfile
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/afford", tags=["afford"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]

Verdict = Literal["yes", "tight", "no"]
AltKind = Literal["later", "split", "smaller", "financing"]
RANK: dict[str, int] = {"no": 0, "tight": 1, "yes": 2}
MIN_FLOOR_CENTS = 100_000  # below €1,000 a small business is one surprise away from short
MAX_AMOUNT_CENTS = 10_000_000_00
MAX_SPLIT = 6
MIN_SMALLER_CENTS = 10_000  # don't suggest "spend up to €40"


# ---- Models ---------------------------------------------------------------------------
class AffordIn(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    amount_cents: int = Field(gt=0, le=MAX_AMOUNT_CENTS)
    start_date: date
    instalments: int = Field(default=1, ge=1, le=12)

    @field_validator("label")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Say what you want to buy")
        return v


class Payment(BaseModel):
    date: date
    amount_cents: int
    in_horizon: bool


class Low(BaseModel):
    cents: int
    date: date


class Point(BaseModel):
    date: date
    current_cents: int
    with_cents: int


class Alternative(BaseModel):
    kind: AltKind
    verdict: Verdict
    start_date: date
    instalments: int
    # Total amount; for "financing", the extra cash needed, and start_date is when it's needed.
    amount_cents: int
    instalment_cents: int  # size of each payment (first one may be a few cents more)
    worst_cents: int


class AffordOut(BaseModel):
    today: date
    horizon_end: date
    label: str
    amount_cents: int
    instalments: int
    payments: list[Payment]
    payments_beyond_horizon: int
    verdict: Verdict
    buffer_cents: int
    floor_cents: int  # what "comfortable" means here: max(buffer, €1,000)
    current_lowest: Low  # whole 90 days, current plan
    with_lowest: Low  # whole 90 days, with the purchase
    worst: Low  # with the purchase, from the first payment on (drives the verdict)
    current_worst: Low  # current plan, same window
    already_short: bool  # the current plan already drops below zero in that window
    short_cents: int  # how far below zero the purchase takes you (0 if it doesn't)
    max_comfortable_cents: int  # biggest single payment on start_date that stays comfortable
    earliest_comfortable_date: date | None  # earliest single-payment date that is a "yes"
    earliest_possible_date: date | None  # earliest single-payment date that avoids a shortfall
    headline_en: str
    headline_el: str
    detail_en: str
    detail_el: str
    reasons_en: list[str]
    reasons_el: list[str]
    points: list[Point]
    alternatives: list[Alternative]


# ---- Pure helpers (unit-tested) -------------------------------------------------------
def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(d.day, last))


def schedule(amount_cents: int, start: date, instalments: int) -> list[tuple[date, int]]:
    """Monthly payments from `start`; the first one carries the rounding cents."""
    base, rest = divmod(amount_cents, instalments)
    return [(add_months(start, k), base + (rest if k == 0 else 0)) for k in range(instalments)]


def with_purchase(balances: list[int], today: date, payments: list[tuple[date, int]]) -> list[int]:
    """The balance path after paying `payments` (only those inside the horizon count)."""
    out_by_idx: dict[int, int] = {}
    for d, cents in payments:
        i = (d - today).days
        if 0 <= i < len(balances):
            out_by_idx[i] = out_by_idx.get(i, 0) + cents
    paid, out = 0, []
    for i, b in enumerate(balances):
        paid += out_by_idx.get(i, 0)
        out.append(b - paid)
    return out


def judge(path: list[int], first_idx: int, floor: int) -> tuple[Verdict, int, int]:
    """(verdict, worst balance, its index) over the days from the first payment on."""
    window = path[first_idx:]
    worst = min(window)
    idx = first_idx + window.index(worst)
    if worst < 0:
        return "no", worst, idx
    return ("tight" if worst < floor else "yes"), worst, idx


def suffix_min(balances: list[int]) -> list[int]:
    out = list(balances)
    for i in range(len(out) - 2, -1, -1):
        out[i] = min(out[i], out[i + 1])
    return out


# ---- Wording --------------------------------------------------------------------------
# Noun phrases for what lands around the worst day, in both languages.
CAUSE_WORDS: dict[str, tuple[str, str]] = {
    "vat": ("the VAT return", "η δήλωση ΦΠΑ"),
    "payroll": ("payroll", "η μισθοδοσία"),
    "payroll_13th": ("the 13th salary", "ο 13ος μισθός"),
    "social_insurance": ("social insurance", "οι κοινωνικές ασφαλίσεις"),
    "rent": ("rent", "το ενοίκιο"),
    "drawings": ("your drawings", "οι αναλήψεις σας"),
    "fees": ("card terminal fees", "οι χρεώσεις τερματικού"),
}


def _cause(e: Event) -> tuple[str, str]:
    amount_en, amount_el = eur(abs(e.amount_cents)), eur(abs(e.amount_cents), "el")
    if e.category in CAUSE_WORDS:
        en, el = CAUSE_WORDS[e.category]
    elif e.category in ("bill", "supplier"):
        name = e.label.split(":")[0].strip()
        en, el = f"the {name} bill", f"η πληρωμή προς {name}"
    else:
        en = el = e.label
    return f"{en} ({amount_en})", f"{el} ({amount_el})"


def causes(f: Forecast, worst_day: date) -> list[Event]:
    """The two biggest regular payments on the worst day or the three days before it."""
    near = [
        e
        for e in f.events
        if e.amount_cents < 0
        and worst_day - timedelta(days=3) <= e.date <= worst_day
        and e.source != "plan:one_off"
        and e.category != "card_sales"
    ]
    if not near:
        return []
    biggest = -min(e.amount_cents for e in near)
    big = [e for e in near if -e.amount_cents >= max(biggest // 4, 50_000)]
    return sorted(big, key=lambda e: e.amount_cents)[:2]


def _join(items: list[str], word: str) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


def _when(body: AffordIn, payments: list[tuple[date, int]]) -> tuple[str, str]:
    if body.instalments == 1:
        return f"on {day(body.start_date)}", f"στις {day(body.start_date, 'el')}"
    each = payments[-1][1]
    return (
        f"in {body.instalments} monthly payments of {eur(each)} from {day(body.start_date)}",
        f"σε {body.instalments} μηνιαίες δόσεις των {eur(each, 'el')} "
        f"από τις {day(body.start_date, 'el')}",
    )


def _floor_words(buffer: int, floor: int) -> tuple[str, str]:
    if buffer >= floor:
        return (
            f"your {eur(buffer)} safety buffer",
            f"το αποθεματικό ασφαλείας σας ({eur(buffer, 'el')})",
        )
    return eur(floor), f"τα {eur(floor, 'el')}"


# ---- Endpoint -------------------------------------------------------------------------
def _buffer(db: Session) -> int:
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    return row.cash_buffer_cents if row else 0


@router.post("/check", response_model=AffordOut)
async def check(body: AffordIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> AffordOut:
    conn = active_connection(db)
    try:
        inputs = await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    today = inputs.today
    end = today + timedelta(days=HORIZON_DAYS - 1)
    if not today <= body.start_date <= end:
        raise HTTPException(
            status_code=422, detail=f"Pick a date between {day(today)} and {day(end)}"
        )

    rows = service.active_adjustments(db)
    base_adj = service.adjustments_from_rows(inputs, rows)
    current = service.run(inputs, base_adj)
    payments = schedule(body.amount_cents, body.start_date, body.instalments)
    adj = service.copy_adjustments(base_adj)
    for d, cents in payments:
        adj.extra.append((d, -cents, body.label, "one_off"))
    after = service.run(inputs, adj)

    cur = [p["balance_cents"] for p in current.points]
    new = [p["balance_cents"] for p in after.points]
    dates = [date.fromisoformat(p["date"]) for p in current.points]
    buffer = _buffer(db)
    floor = max(buffer, MIN_FLOOR_CENTS)
    first = (body.start_date - today).days

    verdict, worst, worst_i = judge(new, first, floor)
    _, cur_worst, cur_worst_i = judge(cur, first, floor)
    already_short = cur_worst < 0
    sm = suffix_min(cur)

    def first_date(level: int) -> date | None:
        return next((dates[i] for i in range(len(sm)) if sm[i] - body.amount_cents >= level), None)

    earliest_comfortable = first_date(floor)
    earliest_possible = first_date(0)
    max_comfortable = max(0, sm[first] - floor)

    alternatives = _alternatives(
        body, verdict, cur, today, end, floor, earliest_comfortable, earliest_possible,
        sm[first],
    )  # fmt: skip

    # ---- Words
    label = body.label
    when_en, when_el = _when(body, payments)
    floor_en, floor_el = _floor_words(buffer, floor)
    lead_en = f"{label}, {eur(body.amount_cents)} {when_en}"
    lead_el = f"{label}, {eur(body.amount_cents, 'el')} {when_el}"
    wd = dates[worst_i]
    reasons_en: list[str] = []
    reasons_el: list[str] = []
    if verdict == "yes":
        headline_en, headline_el = "Yes, you can afford it.", "Ναι, μπορείτε να το αντέξετε."
        detail_en = (
            f"{lead_en}: your balance never drops below {eur(worst)} (lowest on {day(wd)}), "
            f"so you stay above {floor_en}."
        )
        detail_el = (
            f"{lead_el}: το υπόλοιπό σας δεν πέφτει κάτω από {eur(worst, 'el')} "
            f"(χαμηλότερο στις {day(wd, 'el')}), άρα μένετε πάνω από {floor_el}."
        )
    elif verdict == "tight":
        headline_en, headline_el = "Yes, but it's tight.", "Ναι, αλλά θα είναι σφιχτά."
        detail_en = (
            f"{lead_en}: you can still pay everything, but your balance would drop to "
            f"{eur(worst)} on {day(wd)}, below {floor_en}."
        )
        detail_el = (
            f"{lead_el}: θα πληρώσετε ό,τι χρωστάτε, αλλά το υπόλοιπό σας θα πέσει στα "
            f"{eur(worst, 'el')} στις {day(wd, 'el')}, κάτω από {floor_el}."
        )
    else:
        headline_en, headline_el = "Not yet.", "Όχι ακόμα."
        why = causes(after, wd)
        why_en = [_cause(e)[0] for e in why]
        why_el = [_cause(e)[1] for e in why]
        verb_en = "goes" if len(why) == 1 else "go"
        tail_en = f", when {_join(why_en, 'and')} {verb_en} out" if why else ""
        verb_el = "φεύγει" if len(why) == 1 else "φεύγουν"
        tail_el = f", τότε που {verb_el} {_join(why_el, 'και')}" if why else ""
        if already_short:
            cd = dates[cur_worst_i]
            detail_en = (
                f"You're already heading for a shortfall of {eur(-cur_worst)} on {day(cd)}. "
                f"{lead_en} would make it {eur(-worst)} on {day(wd)}{tail_en}."
            )
            detail_el = (
                f"Ήδη οδεύετε προς έλλειμμα {eur(-cur_worst, 'el')} στις {day(cd, 'el')}. "
                f"{lead_el}: το έλλειμμα θα γινόταν {eur(-worst, 'el')} στις "
                f"{day(wd, 'el')}{tail_el}."
            )
            reasons_en.append(
                "Close that gap first: the plan on your overview shows how, then check again."
            )
            reasons_el.append(
                "Κλείστε πρώτα αυτό το κενό: το πλάνο στην Επισκόπηση δείχνει πώς, "
                "και μετά ελέγξτε ξανά."
            )
        else:
            detail_en = f"{lead_en}: you'd be {eur(-worst)} short on {day(wd)}{tail_en}."
            detail_el = (
                f"{lead_el}: θα σας λείπουν {eur(-worst, 'el')} στις {day(wd, 'el')}{tail_el}."
            )

    beyond = [(d, c) for d, c in payments if d > end]
    if beyond:
        reasons_en.append(
            f"{len(beyond)} of the {len(payments)} payments fall after {day(end)}, beyond the "
            "90 days Tameio can see, so they aren't part of this check."
        )
        reasons_el.append(
            f"{len(beyond)} από τις {len(payments)} δόσεις πέφτουν μετά τις {day(end, 'el')}, "
            "πέρα από τις 90 μέρες που βλέπει το Tameio, γι' αυτό δεν μετράνε σε αυτόν τον έλεγχο."
        )
    plan = any(r.source != "user" for r in rows)
    mine = any(r.source == "user" for r in rows)
    incl_en = {
        (True, True): ", including Tameio's approved plan and your what-ifs.",
        (True, False): ", including Tameio's approved plan.",
        (False, True): ", including your what-ifs.",
        (False, False): ".",
    }[(plan, mine)]
    incl_el = {
        (True, True): ", μαζί με το εγκεκριμένο πλάνο του Tameio και τα σενάριά σας.",
        (True, False): ", μαζί με το εγκεκριμένο πλάνο του Tameio.",
        (False, True): ", μαζί με τα σενάριά σας.",
        (False, False): ".",
    }[(plan, mine)]
    reasons_en.append(
        f"Checked against your live forecast to {day(end)}: "
        f"{eur(current.opening_balance_cents)} in the bank today{incl_en}"
    )
    reasons_el.append(
        f"Ελέγχθηκε με τη ζωντανή πρόβλεψη μέχρι τις {day(end, 'el')}: "
        f"{eur(current.opening_balance_cents, 'el')} στον λογαριασμό σήμερα{incl_el}"
    )

    return AffordOut(
        today=today,
        horizon_end=end,
        label=label,
        amount_cents=body.amount_cents,
        instalments=body.instalments,
        payments=[Payment(date=d, amount_cents=c, in_horizon=d <= end) for d, c in payments],
        payments_beyond_horizon=len(beyond),
        verdict=verdict,
        buffer_cents=buffer,
        floor_cents=floor,
        current_lowest=Low(cents=current.lowest_balance_cents, date=current.lowest_date),
        with_lowest=Low(cents=after.lowest_balance_cents, date=after.lowest_date),
        worst=Low(cents=worst, date=wd),
        current_worst=Low(cents=cur_worst, date=dates[cur_worst_i]),
        already_short=already_short,
        short_cents=max(0, -worst),
        max_comfortable_cents=max_comfortable,
        earliest_comfortable_date=earliest_comfortable,
        earliest_possible_date=earliest_possible,
        headline_en=headline_en,
        headline_el=headline_el,
        detail_en=detail_en,
        detail_el=detail_el,
        reasons_en=reasons_en,
        reasons_el=reasons_el,
        points=[
            Point(date=d, current_cents=c, with_cents=n)
            for d, c, n in zip(dates, cur, new, strict=True)
        ],
        alternatives=alternatives,
    )


def _alternatives(
    body: AffordIn,
    verdict: Verdict,
    cur: list[int],
    today: date,
    end: date,
    floor: int,
    earliest_comfortable: date | None,
    earliest_possible: date | None,
    room: int,
) -> list[Alternative]:
    """Ways to make it fit better: split it, wait, spend less, or line up more cash."""
    if verdict == "yes":
        return []
    out: list[Alternative] = []

    def alt(kind: AltKind, start: date, n: int, amount: int) -> Alternative:
        plan = schedule(amount, start, n)
        v, worst, _ = judge(with_purchase(cur, today, plan), (start - today).days, floor)
        return Alternative(
            kind=kind,
            verdict=v,
            start_date=start,
            instalments=n,
            amount_cents=amount,
            instalment_cents=plan[-1][1],
            worst_cents=worst,
        )

    # Split: the fewest monthly payments (all inside the horizon) that improve the verdict.
    splits = [
        alt("split", body.start_date, n, body.amount_cents)
        for n in range(2, MAX_SPLIT + 1)
        if n != body.instalments and add_months(body.start_date, n - 1) <= end
    ]
    better = [s for s in splits if RANK[s.verdict] > RANK[verdict]]
    if better:
        top = max(RANK[s.verdict] for s in better)
        out.append(next(s for s in better if RANK[s.verdict] == top))

    # Later: the earliest single payment that is comfortable (or at least not short).
    later = earliest_comfortable or (earliest_possible if verdict == "no" else None)
    if later and (later != body.start_date or body.instalments != 1):
        a = alt("later", later, 1, body.amount_cents)
        if RANK[a.verdict] > RANK[verdict]:
            out.append(a)

    # Smaller: the most you could spend on the date you picked, in one go (whole €100s),
    # comfortably if possible, otherwise without running short.
    for level in (floor, 0):
        rounded = max(0, room - level) // 10_000 * 10_000
        if MIN_SMALLER_CENTS <= rounded < body.amount_cents:
            a = alt("smaller", body.start_date, 1, rounded)
            if RANK[a.verdict] > RANK[verdict]:
                out.append(a)
                break

    # Financing: if nothing above makes it comfortable, how much extra cash would, and by when.
    if not any(a.verdict == "yes" for a in out):
        plan = schedule(body.amount_cents, body.start_date, body.instalments)
        path = with_purchase(cur, today, plan)
        first = (body.start_date - today).days
        below = next(i for i in range(first, len(path)) if path[i] < floor)
        need = floor - min(path[first:])
        need = -(-need // 10_000) * 10_000  # round up to whole €100s
        out.append(
            Alternative(
                kind="financing",
                verdict="yes",
                start_date=today + timedelta(days=below),
                instalments=body.instalments,
                amount_cents=need,
                instalment_cents=need,
                worst_cents=min(path[first:]) + need,
            )
        )
    return out
