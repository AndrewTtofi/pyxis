"""Smart loans, the pure part: Bank of Cyprus loan options, the cash-flow risk grade (A–E) and
the mock bank's rules decision. No database, no I/O (app/loans/service.py gathers the facts).

Rules, simple enough to say out loud:
- Options are indicative products (constants in app/routers/financing.py, app/growth/plan.py and
  app/agents/financing.py), each with its monthly payment, total interest and its effect on the
  forecast (business: the lowest balance with the repayments; personal: free cash a month).
- The risk grade scores each factor good (3) / ok (2) / weak (1) / bad (0). A ≥ 85% of the
  points, B ≥ 70%, C ≥ 55%, D ≥ 40%, else E. One bad factor caps the grade at D, two make it E.
  Pyxis won't submit an E.
- Mock decision (demo data only): A/B pre-approved in full, C conditional, D conditional on a
  smaller amount. Offers expire after 30 days.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel

from app.agents.text import day, eur
from app.growth.plan import EQUIPMENT_APR, EQUIPMENT_TERM
from app.routers.afford import judge, with_purchase
from app.routers.financing import (
    CARD_INSTALMENT_MAX_CENTS,
    CARD_INSTALMENT_MONTHS,
    PERSONAL_LOAN_APR,
    PERSONAL_LOAN_TERMS,
    WORKING_CAPITAL_LINE_APR,
    WORKING_CAPITAL_LINE_TERM,
    add_months,
    monthly_payment,
    schedule,
)

Workspace = Literal["business", "personal"]
Status = Literal["good", "ok", "weak", "bad"]
Grade = Literal["A", "B", "C", "D", "E"]
POINTS: dict[str, int] = {"good": 3, "ok": 2, "weak": 1, "bad": 0}
GRADE_FLOORS: list[tuple[Grade, float]] = [("A", 0.85), ("B", 0.70), ("C", 0.55), ("D", 0.40)]
GRADES: list[Grade] = ["A", "B", "C", "D", "E"]
OFFER_DAYS = 30
STEP_CENTS = 10_000  # "what would change it" amounts in whole €100s


# ---- Models -------------------------------------------------------------------------------
class Factor(BaseModel):
    key: str
    status: Status
    label_en: str
    label_el: str
    value_en: str
    value_el: str
    reason_en: str
    reason_el: str


class Risk(BaseModel):
    grade: Grade
    score: float  # share of the points, 0..1
    submittable: bool
    headline_en: str
    headline_el: str
    factors: list[Factor]
    # For a D or an E: what would change the grade (smaller amount, longer term, fixes first).
    improve_en: list[str] = []
    improve_el: list[str] = []


class LoanOption(BaseModel):
    id: str
    kind: Literal["equipment", "working_capital", "consumer", "instalments", "mortgage", "car"]
    product_en: str
    product_el: str
    amount_cents: int
    term_months: int
    apr: float
    monthly_cents: int
    total_interest_cents: int
    total_repayable_cents: int
    first_payment: date
    # Effect on the forecast. Business: lowest balance with the repayments (and when).
    lowest_cents: int | None = None
    lowest_date: date | None = None
    # Personal: free cash a month after the repayment.
    free_monthly_after_cents: int | None = None
    risk: Risk
    # One plain sentence for the customer: the payment, the grade and why.
    summary_en: str = ""
    summary_el: str = ""


# ---- Facts (gathered by service.py) -------------------------------------------------------
@dataclass
class BusinessFacts:
    today: date
    name: str
    floor_cents: int  # max(owner's buffer, €1,000)
    balances: list[int]  # the live forecast path (plan + what-ifs), one per day
    dates: list[date]
    current_lowest_cents: int
    current_lowest_date: date
    monthly_left_cents: int  # avg sales minus running costs and VAT, before drawings
    existing_monthly_cents: int  # repayments of loans already running (bridge, accepted loans)
    lowest_month_share: float  # lowest month of card sales / average
    avg_days_late: int
    invoices_paid: int
    invoices_on_time: int
    invoices_overdue: int
    has_existing_loans: bool
    free_fixes: list[dict] = field(default_factory=list)  # open plan actions (title, cents)


@dataclass
class PersonalFacts:
    today: date
    name: str  # first and last name only: no ID numbers ever
    income_monthly_cents: int
    income_months: int  # months with a salary, of `months_seen`
    months_seen: int
    income_spread: float  # (max - min) / average monthly income
    free_monthly_cents: int  # average income minus spending, last full months
    spare_cents: int  # current account minus what's needed in the next 30 days
    comfortable_cents: int  # spare minus the top-up the emergency fund needs
    emergency_cents: int
    essentials_monthly_cents: int
    existing_monthly_cents: int  # loans accepted in Pyxis + card minimum payment
    overdraft_days: int  # days the current account was below zero (history)
    free_fixes: list[dict] = field(default_factory=list)


# ---- Options ------------------------------------------------------------------------------
def _option(
    oid: str,
    kind: str,
    product: tuple[str, str],
    amount: int,
    term: int,
    apr: float,
    payout: date,
    risk_fn: Callable[[int, int], Risk],
    effect: Callable[[int, list[tuple[date, int]]], dict],
) -> LoanOption:
    rows = schedule(amount, apr, term, payout)
    monthly = monthly_payment(amount, apr, term)
    payments = [(r.date, r.payment_cents) for r in rows]
    return LoanOption(
        id=oid,
        kind=kind,  # type: ignore[arg-type]
        product_en=product[0],
        product_el=product[1],
        amount_cents=amount,
        term_months=term,
        apr=apr,
        monthly_cents=monthly,
        total_interest_cents=sum(r.interest_cents for r in rows),
        total_repayable_cents=sum(r.payment_cents for r in rows),
        first_payment=rows[0].date,
        risk=risk_fn(amount, monthly),
        **effect(monthly, payments),
    )


def pct(apr: float, lang: str = "en") -> str:
    s = f"{apr * 100:.1f}%"
    return s.replace(".", ",") if lang == "el" else s


def business_options(f: BusinessFacts, amount: int, start: date) -> list[LoanOption]:
    def risk_fn(a: int, monthly: int) -> Risk:
        return business_risk(f, a, monthly, _biz_lowest(f, start, a, monthly)[0])

    def effect(monthly: int, payments: list[tuple[date, int]]) -> dict:
        low, low_date = _biz_lowest(f, start, amount, monthly)
        return {"lowest_cents": low, "lowest_date": low_date}

    def name(en: str, el: str, term: int, apr: float) -> tuple[str, str]:
        return (
            f"Bank of Cyprus {en}, {term} months, {pct(apr)} APR (indicative)",
            f"{el} Τράπεζας Κύπρου, {term} μήνες, {pct(apr, 'el')} ΣΕΠΕ (ενδεικτικά)",
        )

    return [
        _option("equipment_48", "equipment", name("equipment loan", "Δάνειο εξοπλισμού",
                EQUIPMENT_TERM, EQUIPMENT_APR), amount, EQUIPMENT_TERM, EQUIPMENT_APR, start,
                risk_fn, effect),
        _option("equipment_24", "equipment", name("equipment loan", "Δάνειο εξοπλισμού", 24,
                EQUIPMENT_APR), amount, 24, EQUIPMENT_APR, start, risk_fn, effect),
        _option("working_capital_12", "working_capital", name("working-capital line",
                "Γραμμή κεφαλαίου κίνησης", WORKING_CAPITAL_LINE_TERM, WORKING_CAPITAL_LINE_APR),
                amount, WORKING_CAPITAL_LINE_TERM, WORKING_CAPITAL_LINE_APR, start, risk_fn,
                effect),
    ]  # fmt: skip


def personal_options(f: PersonalFacts, amount: int, start: date) -> list[LoanOption]:
    def risk_fn(a: int, monthly: int) -> Risk:
        return personal_risk(f, a, monthly)

    def effect(monthly: int, payments: list[tuple[date, int]]) -> dict:
        return {"free_monthly_after_cents": f.free_monthly_cents - monthly}

    out: list[LoanOption] = []
    if amount <= CARD_INSTALMENT_MAX_CENTS:
        n = CARD_INSTALMENT_MONTHS
        out.append(
            _option("instalments_6", "instalments", (
                f"Bank of Cyprus card, {n} interest-free instalments (participating merchants)",
                f"Κάρτα Τράπεζας Κύπρου, {n} άτοκες δόσεις (συνεργαζόμενα καταστήματα)"),
                amount, n, 0.0, start, risk_fn, effect)
        )  # fmt: skip
    for term in PERSONAL_LOAN_TERMS:
        out.append(
            _option(f"consumer_{term}", "consumer", (
                f"Bank of Cyprus consumer loan, {term} months, {pct(PERSONAL_LOAN_APR)} APR "
                "(indicative)",
                f"Καταναλωτικό δάνειο Τράπεζας Κύπρου, {term} μήνες, "
                f"{pct(PERSONAL_LOAN_APR, 'el')} ΣΕΠΕ (ενδεικτικά)"),
                amount, term, PERSONAL_LOAN_APR, start, risk_fn, effect)
        )  # fmt: skip
    return out


# ---- Purpose kinds: checkout instalments, mortgage, car (indicative products) ----------------
LoanKind = Literal["general", "checkout", "mortgage", "car"]
# "Pay in 3, 6 or 12 instalments with Bank of Cyprus" at a Jinius Marketplace checkout.
CHECKOUT_OPTIONS: list[tuple[int, float]] = [(3, 0.0), (6, 0.0), (12, 0.079)]
CHECKOUT_MAX_CENTS = 500_000  # €5,000: bigger purchases go through a consumer loan
# Mortgage and car loans: indicative rates and terms, labelled as such everywhere.
MORTGAGE_APR = 0.042
MORTGAGE_TERMS = (300, 360, 240)  # 25, 30, 20 years
MORTGAGE_LTV = 0.80  # so the deposit is 20% of the price
CAR_APR = 0.065
CAR_TERMS = (60, 84, 36)  # 5, 7, 3 years
CAR_LTV = 0.80
NOT_FOR_INSTALMENTS: tuple[Grade, ...] = ("D", "E")
INDICATIVE = ("Indicative: Bank of Cyprus rules, rates and terms may differ.",
              "Ενδεικτικά: οι κανόνες, τα επιτόκια και οι όροι της Τράπεζας Κύπρου μπορεί να "
              "διαφέρουν.")  # fmt: skip


def facts_for(f: PersonalFacts, kind: str, rent_cents: int) -> PersonalFacts:
    """A home loan replaces the rent: its repayment is judged against free cash plus the rent."""
    if kind == "mortgage" and rent_cents > 0:
        from dataclasses import replace

        return replace(f, free_monthly_cents=f.free_monthly_cents + rent_cents)
    return f


def kind_options(f: PersonalFacts, kind: str, amount: int, start: date) -> list[LoanOption]:
    """Checkout instalments (3/6/12), a mortgage (25/30/20 years) or a car loan (5/7/3 years)."""

    def risk_fn(a: int, monthly: int) -> Risk:
        return personal_risk(f, a, monthly)

    def effect(monthly: int, payments: list[tuple[date, int]]) -> dict:
        return {"free_monthly_after_cents": f.free_monthly_cents - monthly}

    out: list[LoanOption] = []
    if kind == "checkout":
        for n, apr in CHECKOUT_OPTIONS:
            m = monthly_payment(amount, apr, n)
            free = "interest-free" if apr == 0 else f"{pct(apr)} APR (indicative)"
            free_el = "άτοκα" if apr == 0 else f"{pct(apr, 'el')} ΣΕΠΕ (ενδεικτικά)"
            out.append(_option(f"checkout_{n}", "instalments", (
                f"Bank of Cyprus instalments: {n} payments of {eur(m)}, {free}",
                f"Δόσεις Τράπεζας Κύπρου: {n} δόσεις των {eur(m, 'el')}, {free_el}"),
                amount, n, apr, start, risk_fn, effect))  # fmt: skip
        return out
    terms, apr, en, el = (
        (MORTGAGE_TERMS, MORTGAGE_APR, "home loan", "Στεγαστικό δάνειο")
        if kind == "mortgage" else (CAR_TERMS, CAR_APR, "car loan", "Δάνειο αυτοκινήτου")
    )  # fmt: skip
    for term in terms:
        years = term // 12
        out.append(_option(f"{kind}_{term}", kind, (
            f"Bank of Cyprus {en}, {years} years, {pct(apr)} APR (indicative)",
            f"{el} Τράπεζας Κύπρου, {years} χρόνια, {pct(apr, 'el')} ΣΕΠΕ (ενδεικτικά)"),
            amount, term, apr, start, risk_fn, effect))  # fmt: skip
    return out


GRADE_SENTENCE: dict[str, tuple[str, str]] = {
    "A": ("Grade A: the instalments fit easily in what you keep each month.",
          "Βαθμός A: οι δόσεις χωρούν άνετα σε όσα σας μένουν κάθε μήνα."),
    "B": ("Grade B: the instalments fit in what you keep each month.",
          "Βαθμός B: οι δόσεις χωρούν σε όσα σας μένουν κάθε μήνα."),
    "C": ("Grade C: it fits, but only just.", "Βαθμός C: χωράει, αλλά οριακά."),
    "D": ("Grade D: the instalments would be hard to keep up.",
          "Βαθμός D: οι δόσεις θα ήταν δύσκολο να βγαίνουν."),
    "E": ("Grade E: you can't afford these instalments right now.",
          "Βαθμός E: αυτές οι δόσεις δεν σας βγαίνουν αυτή τη στιγμή."),
}  # fmt: skip


def checkout_verdict(f: PersonalFacts, amount: int, best: LoanOption, today: date) -> dict:
    """Instalments only when they fit (grade A-C). Otherwise: save and pay cash later, or a
    smaller item that does fit."""
    g = best.risk.grade
    available = g not in NOT_FOR_INSTALMENTS and amount <= CHECKOUT_MAX_CENTS
    out: dict = {"available": available, "grade": g,
                 "sentence_en": GRADE_SENTENCE[g][0], "sentence_el": GRADE_SENTENCE[g][1],
                 "merchant_paid_en": "The shop is paid in full today by Bank of Cyprus. You pay "
                 "Bank of Cyprus in instalments.",
                 "merchant_paid_el": "Το κατάστημα πληρώνεται ολόκληρο σήμερα από την Τράπεζα "
                 "Κύπρου. Εσείς πληρώνετε την Τράπεζα Κύπρου σε δόσεις."}  # fmt: skip
    if available:
        return out
    save = max(STEP_CENTS // 2, (max(0, f.free_monthly_cents) // 2) // 1000 * 1000)
    months = max(1, math.ceil(max(0, amount - max(0, f.spare_cents)) / save)) if save else 0
    smaller = 0
    a = (amount // STEP_CENTS) * STEP_CENTS
    while a >= STEP_CENTS:
        m = monthly_payment(a, CHECKOUT_OPTIONS[-1][1], CHECKOUT_OPTIONS[-1][0])
        if personal_risk(f, a, m).grade not in NOT_FOR_INSTALMENTS and a < amount:
            smaller = a
            break
        a -= STEP_CENTS
    later = add_months(today, months) if months else None
    en = []
    el = []
    if later:
        from app.agents.text import MONTHS_EL, MONTHS_EN

        en.append(
            f"Save {eur(save)} a month and pay cash around {MONTHS_EN[later.month - 1]} "
            f"{later.year}."
        )
        el.append(f"Βάλτε στην άκρη {eur(save, 'el')} τον μήνα και πληρώστε μετρητά γύρω στα "
                  f"μέσα {MONTHS_EL[later.month - 1]} {later.year}.")  # fmt: skip
    if smaller:
        en.append(f"Or choose something up to {eur(smaller)}: that fits in instalments.")
        el.append(f"Ή διαλέξτε κάτι έως {eur(smaller, 'el')}: αυτό χωράει σε δόσεις.")
    out |= {"alternative_en": " ".join(en), "alternative_el": " ".join(el),
            "save_monthly_cents": save, "cash_later_date": later, "max_price_cents": smaller}  # fmt: skip
    return out


def recommended(options: list[LoanOption]) -> LoanOption:
    """The best grade, then the lowest total cost."""
    return min(options, key=lambda o: (GRADES.index(o.risk.grade), o.total_interest_cents))


def _biz_lowest(f: BusinessFacts, start: date, amount: int, monthly: int) -> tuple[int, date]:
    """Lowest balance with the purchase paid by the loan (payout = price, same day), so only the
    repayments move the path."""
    del amount
    pays = [(add_months(start, n), monthly) for n in range(1, 13)]
    path = with_purchase(f.balances, f.today, pays)
    i = path.index(min(path))
    return path[i], f.dates[i]


def cash_verdict(f: BusinessFacts, start: date, amount: int) -> tuple[str, int, date]:
    """Paying cash on `start`: (yes | tight | no, worst balance, its date), as Can I afford it."""
    path = with_purchase(f.balances, f.today, [(start, amount)])
    verdict, worst, idx = judge(path, max(0, (start - f.today).days), f.floor_cents)
    return verdict, worst, f.dates[idx]


# ---- Risk ---------------------------------------------------------------------------------
def _grade(factors: list[Factor], hard_e: bool = False) -> tuple[Grade, float]:
    score = sum(POINTS[x.status] for x in factors) / (3 * len(factors))
    grade: Grade = next((g for g, floor in GRADE_FLOORS if score >= floor), "E")
    bad = sum(1 for x in factors if x.status == "bad")
    if bad >= 2 or hard_e:
        grade = "E"
    elif bad == 1 and GRADES.index(grade) < GRADES.index("D"):
        grade = "D"
    return grade, round(score, 3)


HEADLINES: dict[str, tuple[str, str]] = {
    "A": ("Strong: the repayments fit comfortably.",
          "Πολύ καλή: οι δόσεις χωρούν άνετα."),
    "B": ("Good: the repayments fit, with a little less room.",
          "Καλή: οι δόσεις χωρούν, με λίγο λιγότερο περιθώριο."),
    "C": ("Fair: it fits, but the bank may ask for conditions.",
          "Μέτρια: χωράει, αλλά η τράπεζα μπορεί να βάλει όρους."),
    "D": ("Weak: likely a smaller amount or extra conditions.",
          "Αδύναμη: πιθανόν μικρότερο ποσό ή επιπλέον όροι."),
    "E": ("Too risky right now: Pyxis won't send this application.",
          "Πολύ ριψοκίνδυνο αυτή τη στιγμή: η Pyxis δεν θα στείλει αυτή την αίτηση."),
}  # fmt: skip


def _risk(factors: list[Factor], hard_e: bool = False) -> Risk:
    grade, score = _grade(factors, hard_e)
    en, el = HEADLINES[grade]
    return Risk(grade=grade, score=score, submittable=grade != "E", headline_en=en,
                headline_el=el, factors=factors)  # fmt: skip


def _f(key: str, status: Status, label: tuple[str, str], value: tuple[str, str],
       reason: tuple[str, str]) -> Factor:  # fmt: skip
    return Factor(key=key, status=status, label_en=label[0], label_el=label[1],
                  value_en=value[0], value_el=value[1], reason_en=reason[0],
                  reason_el=reason[1])  # fmt: skip


def _ratio(x: float, lang: str = "en") -> str:
    s = f"{x:.1f}×"
    return s.replace(".", ",") if lang == "el" else s


def business_risk(f: BusinessFacts, amount: int, monthly: int, lowest_with: int) -> Risk:
    del amount
    service = monthly + f.existing_monthly_cents
    dscr = f.monthly_left_cents / service if service else 99.0
    factors = []

    st: Status = "good" if dscr >= 2 else "ok" if dscr >= 1.4 else "weak" if dscr >= 1 else "bad"
    factors.append(_f("dscr", st, ("Debt-service cover", "Κάλυψη δόσεων"),
        (_ratio(dscr), _ratio(dscr, "el")),
        (f"What the business keeps each month after running costs and VAT "
         f"({eur(f.monthly_left_cents)}) covers all loan "
         f"repayments ({eur(service)} a month) {_ratio(dscr)}.",
         f"Όσα κρατά η επιχείρηση κάθε μήνα μετά τα λειτουργικά έξοδα και τον ΦΠΑ "
         f"({eur(f.monthly_left_cents, 'el')}) καλύπτουν "
         f"όλες τις δόσεις ({eur(service, 'el')} τον μήνα) {_ratio(dscr, 'el')}.")))  # fmt: skip

    st = "good" if lowest_with >= f.floor_cents else "ok" if lowest_with >= 0 else "bad"
    factors.append(_f("buffer", st, ("Buffer after repayments", "Περιθώριο μετά τις δόσεις"),
        (eur(lowest_with), eur(lowest_with, "el")),
        ((f"With the repayments the balance stays above your {eur(f.floor_cents)} floor."
          if st == "good" else
          f"With the repayments the balance dips to {eur(lowest_with)}, under your "
          f"{eur(f.floor_cents)} floor." if st == "ok" else
          f"With the repayments the balance goes {eur(-lowest_with)} below zero."),
         (f"Με τις δόσεις το υπόλοιπο μένει πάνω από το όριο των {eur(f.floor_cents, 'el')}."
          if st == "good" else
          f"Με τις δόσεις το υπόλοιπο πέφτει στα {eur(lowest_with, 'el')}, κάτω από το όριο "
          f"των {eur(f.floor_cents, 'el')}." if st == "ok" else
          f"Με τις δόσεις το υπόλοιπο πέφτει {eur(-lowest_with, 'el')} κάτω από το μηδέν."))))  # fmt: skip

    low = f.current_lowest_cents
    st = "good" if low >= f.floor_cents else "ok" if low >= 0 else "weak"
    factors.append(_f("lowest", st, ("Forecast lowest point", "Χαμηλότερο σημείο πρόβλεψης"),
        (eur(low), eur(low, "el")),
        (f"Before the loan, the 90-day forecast's lowest balance is {eur(low)} on "
         f"{day(f.current_lowest_date)}.",
         f"Πριν από το δάνειο, το χαμηλότερο υπόλοιπο της πρόβλεψης 90 ημερών είναι "
         f"{eur(low, 'el')} στις {day(f.current_lowest_date, 'el')}.")))  # fmt: skip

    s = f.lowest_month_share
    st = "good" if s >= 0.8 else "ok" if s >= 0.6 else "weak"
    factors.append(_f("volatility", st, ("Income steadiness", "Σταθερότητα εσόδων"),
        (f"{round(s * 100)}%", f"{round(s * 100)}%"),
        (f"The weakest month of card sales was {round(s * 100)}% of the average.",
         f"Ο πιο αδύναμος μήνας πωλήσεων με κάρτα ήταν το {round(s * 100)}% του μέσου όρου.")))  # fmt: skip

    d = f.avg_days_late
    st = "good" if d <= 5 else "ok" if d <= 15 else "weak"
    factors.append(_f("days_to_pay", st, ("Days to get paid", "Μέρες είσπραξης"),
        (f"{d} days late", f"{d} μέρες καθυστέρηση"),
        (f"Customers pay on average {d} days after the due date.",
         f"Οι πελάτες πληρώνουν κατά μέσο όρο {d} μέρες μετά τη λήξη.")))  # fmt: skip

    paid, on_time, overdue = f.invoices_paid, f.invoices_on_time, f.invoices_overdue
    collected = paid / (paid + overdue) if paid + overdue else 1.0
    st = "good" if collected >= 0.9 else "ok" if collected >= 0.75 else "weak"
    factors.append(_f("on_time", st, ("Invoice history (Jinius)", "Ιστορικό τιμολογίων (Jinius)"),
        (f"{paid} paid · {overdue} overdue", f"{paid} πληρωμένα · {overdue} ληξιπρόθεσμα"),
        (f"{paid} Jinius invoices paid ({on_time} on time), {overdue} overdue now: "
         f"{round(collected * 100)}% collected.",
         f"{paid} τιμολόγια Jinius πληρώθηκαν ({on_time} στην ώρα τους), {overdue} είναι "
         f"ληξιπρόθεσμα: εισπράχθηκε το {round(collected * 100)}%.")))  # fmt: skip

    ex = f.existing_monthly_cents
    st = "good" if not f.has_existing_loans and not ex else "ok" if dscr >= 1.4 else "weak"
    factors.append(_f("existing", st, ("Existing loans", "Υφιστάμενα δάνεια"),
        (eur(ex) + "/mo" if ex else "None", eur(ex, "el") + "/μήνα" if ex else "Κανένα"),
        ((f"Already repaying {eur(ex)} a month." if ex else "No other loan repayments."),
         (f"Ήδη αποπληρώνει {eur(ex, 'el')} τον μήνα." if ex
          else "Καμία άλλη δόση δανείου."))))  # fmt: skip

    return _risk(factors, hard_e=lowest_with < 0 and dscr < 1)


def personal_risk(f: PersonalFacts, amount: int, monthly: int) -> Risk:
    del amount
    factors = []
    regular = f.income_months >= f.months_seen and f.income_spread <= 0.1
    st: Status = "good" if regular else "ok" if f.income_months >= f.months_seen - 1 else "weak"
    factors.append(_f("income", st, ("Income regularity", "Σταθερότητα εισοδήματος"),
        (f"{f.income_months}/{f.months_seen} months", f"{f.income_months}/{f.months_seen} μήνες"),
        (f"A salary of about {eur(f.income_monthly_cents)} arrived in {f.income_months} of the "
         f"last {f.months_seen} months.",
         f"Μισθός περίπου {eur(f.income_monthly_cents, 'el')} μπήκε σε {f.income_months} από "
         f"τους τελευταίους {f.months_seen} μήνες.")))  # fmt: skip

    free = f.free_monthly_cents - monthly
    cushion = f.income_monthly_cents // 10
    st = "good" if free >= cushion else "ok" if free >= 0 else "bad"
    factors.append(_f("free_cash", st, ("Free cash after repayment", "Ελεύθερα μετά τη δόση"),
        (eur(free) + "/mo", eur(free, "el") + "/μήνα"),
        (f"You usually keep {eur(f.free_monthly_cents)} a month; after a {eur(monthly)} "
         f"repayment that becomes {eur(free)}.",
         f"Συνήθως σας μένουν {eur(f.free_monthly_cents, 'el')} τον μήνα· μετά από δόση "
         f"{eur(monthly, 'el')} γίνονται {eur(free, 'el')}.")))  # fmt: skip

    months = f.emergency_cents / f.essentials_monthly_cents if f.essentials_monthly_cents else 0
    st = "good" if months >= 3 else "ok" if months >= 1 else "weak"
    m_en = f"{months:.1f}"
    factors.append(_f("safety_net", st, ("Safety-net months", "Μήνες αποθεματικού"),
        (f"{m_en} months", f"{m_en.replace('.', ',')} μήνες"),
        (f"Your savings ({eur(f.emergency_cents)}) cover {m_en} months of essential costs.",
         f"Οι αποταμιεύσεις σας ({eur(f.emergency_cents, 'el')}) καλύπτουν "
         f"{m_en.replace('.', ',')} μήνες βασικών εξόδων.")))  # fmt: skip

    debt = f.existing_monthly_cents + monthly
    dti = debt / f.income_monthly_cents if f.income_monthly_cents else 1.0
    st = "good" if dti <= 0.3 else "ok" if dti <= 0.4 else "weak" if dti <= 0.5 else "bad"
    factors.append(_f("commitments", st, ("Existing commitments", "Υφιστάμενες υποχρεώσεις"),
        (f"{round(dti * 100)}% of income", f"{round(dti * 100)}% του εισοδήματος"),
        (f"All repayments, this one included, would be {eur(debt)} a month: "
         f"{round(dti * 100)}% of your income.",
         f"Όλες οι δόσεις, μαζί με αυτή, θα ήταν {eur(debt, 'el')} τον μήνα: "
         f"το {round(dti * 100)}% του εισοδήματός σας.")))  # fmt: skip

    od = f.overdraft_days
    st = "good" if od == 0 else "ok" if od <= 3 else "weak"
    factors.append(_f("overdraft", st, ("Overdraft days", "Μέρες σε υπερανάληψη"),
        (str(od), str(od)),
        (("Your current account never went below zero." if od == 0 else
          f"Your current account was below zero on {od} days."),
         ("Ο τρεχούμενος δεν πήγε ποτέ κάτω από το μηδέν." if od == 0 else
          f"Ο τρεχούμενος ήταν κάτω από το μηδέν {od} μέρες."))))  # fmt: skip

    return _risk(factors, hard_e=free < 0 and dti > 0.5)


def add_improvements(
    risk: Risk,
    risk_at: Callable[[int], Risk],
    amount: int,
    longer: LoanOption | None,
    fixes: list[dict],
) -> Risk:
    """For a D or an E: the amount that would reach C or better (or D for an E), a longer term,
    and the free fixes."""
    if risk.grade not in ("D", "E"):
        return risk
    en: list[str] = []
    el: list[str] = []
    target = "D" if risk.grade == "E" else "C"
    best = None
    a = (amount // STEP_CENTS - 1) * STEP_CENTS
    while a >= STEP_CENTS:
        if GRADES.index(risk_at(a).grade) <= GRADES.index(target):
            best = a
            break
        a -= max(STEP_CENTS, (amount // 20) // STEP_CENTS * STEP_CENTS)
    if best:
        en.append(f"Borrow up to {eur(best)} instead (grade {risk_at(best).grade}).")
        el.append(f"Δανειστείτε έως {eur(best, 'el')} (βαθμός {risk_at(best).grade}).")
    if longer is not None and GRADES.index(longer.risk.grade) < GRADES.index(risk.grade):
        en.append(
            f"Spread it over {longer.term_months} months: {eur(longer.monthly_cents)} a "
            f"month (grade {longer.risk.grade})."
        )
        el.append(f"Σε {longer.term_months} μήνες: {eur(longer.monthly_cents, 'el')} τον μήνα "
                  f"(βαθμός {longer.risk.grade}).")  # fmt: skip
    if fixes:
        total = sum(int(x.get("cents", 0)) for x in fixes)
        en.append(
            f"Do the free fixes first ({len(fixes)} open, worth {eur(total)}), then ask again."
        )
        el.append(f"Κάντε πρώτα τις δωρεάν κινήσεις ({len(fixes)} ανοιχτές, αξίας "
                  f"{eur(total, 'el')}) και ρωτήστε ξανά.")  # fmt: skip
    weakest = [x for x in risk.factors if x.status in ("bad", "weak")][:2]
    for x in weakest:
        en.append(f"{x.label_en}: {x.reason_en}")
        el.append(f"{x.label_el}: {x.reason_el}")
    return risk.model_copy(update={"improve_en": en, "improve_el": el})


# ---- The mock bank's decision -------------------------------------------------------------
@dataclass
class Decision:
    decision: Literal["preapproved", "conditional", "declined"]
    amount_cents: int
    term_months: int
    apr: float
    conditions: list[str]
    conditions_el: list[str]
    expires_at: date
    reason: str
    reason_el: str


def auto_decision(grade: str, amount: int, term: int, apr: float, today: date,
                  workspace: str) -> Decision:  # fmt: skip
    """Rules on the risk grade (demo data only)."""
    expires = today + timedelta(days=OFFER_DAYS)
    debit = ("Repayments by direct debit from your Bank of Cyprus account.",
             "Δόσεις με άμεση χρέωση από τον λογαριασμό σας στην Τράπεζα Κύπρου.")  # fmt: skip
    if grade in ("A", "B"):
        rate = max(0.0, round(apr - 0.005, 4)) if grade == "A" and apr else apr
        return Decision("preapproved", amount, term, rate, [], [], expires,
                        f"Grade {grade} on the Pyxis cash-flow assessment.",
                        f"Βαθμός {grade} στην αξιολόγηση ταμειακών ροών της Pyxis.")  # fmt: skip
    if grade == "C":
        proof = (("The latest 3 months' payslips.", "Οι 3 τελευταίες μισθοδοτικές καταστάσεις.")
                 if workspace == "personal" else
                 ("Management accounts for the last quarter.",
                  "Λογαριασμοί διαχείρισης για το τελευταίο τρίμηνο."))  # fmt: skip
        return Decision("conditional", amount, term, apr, [proof[0], debit[0]],
                        [proof[1], debit[1]], expires,
                        "Grade C: approved subject to conditions.",
                        "Βαθμός C: εγκρίνεται υπό όρους.")  # fmt: skip
    if grade == "D":
        smaller = max(STEP_CENTS, math.floor(amount * 0.7 / STEP_CENTS) * STEP_CENTS)
        return Decision("conditional", smaller, term, apr, [debit[0]], [debit[1]], expires,
                        f"Grade D: a smaller amount ({eur(smaller)}) fits the cash flow.",
                        f"Βαθμός D: ένα μικρότερο ποσό ({eur(smaller, 'el')}) χωράει στις "
                        "ταμειακές ροές.")  # fmt: skip
    return Decision("declined", 0, term, apr, [], [], expires,
                    "Grade E: the repayments don't fit the cash flow.",
                    "Βαθμός E: οι δόσεις δεν χωρούν στις ταμειακές ροές.")  # fmt: skip


def _years(months: int) -> tuple[str, str]:
    if months % 12 == 0:
        y = months // 12
        return (f"{y} year{'s' if y != 1 else ''}", f"{y} {'χρόνο' if y == 1 else 'χρόνια'}")
    return f"{months} months", f"{months} μήνες"


VERDICT: dict[str, tuple[str, str]] = {
    "A": ("You can easily afford it", "Το αντέχετε άνετα"),
    "B": ("You can afford it", "Το αντέχετε"),
    "C": ("You can afford it, but only just", "Το αντέχετε, αλλά οριακά"),
    "D": ("It would be hard to keep up", "Θα ήταν δύσκολο να το βγάλετε"),
    "E": ("You can't afford this right now", "Δεν το αντέχετε αυτή τη στιγμή"),
}


def with_summary(o: LoanOption, workspace: str) -> LoanOption:
    """ "You can pay €155 a month for 4 years. You can afford it: grade B, your income covers
    this 5 times." Plain words; the APR and interest stay in the details."""
    g = o.risk.grade
    yen, yel = _years(o.term_months)
    v_en, v_el = VERDICT[g]
    f = {x.key: x for x in o.risk.factors}
    if workspace == "business" and "dscr" in f:
        why_en = f"what the business keeps each month covers this {f['dscr'].value_en.replace('×', ' times')}"
        why_el = f"όσα κρατά η επιχείρηση κάθε μήνα το καλύπτουν {f['dscr'].value_el.replace('×', ' φορές')}"
    elif o.free_monthly_after_cents is not None:
        left = o.free_monthly_after_cents
        why_en = (
            f"you'd still have {eur(left)} left each month"
            if left >= 0
            else f"you'd be {eur(-left)} short each month"
        )
        why_el = (
            f"θα σας μένουν ακόμα {eur(left, 'el')} κάθε μήνα"
            if left >= 0
            else f"θα σας λείπουν {eur(-left, 'el')} κάθε μήνα"
        )
    else:
        why_en = why_el = ""
    en = f"You pay {eur(o.monthly_cents)} a month for {yen}. {v_en}: grade {g}"
    el = f"Πληρώνετε {eur(o.monthly_cents, 'el')} τον μήνα για {yel}. {v_el}: βαθμός {g}"
    if why_en:
        en, el = f"{en}, {why_en}.", f"{el}, {why_el}."
    else:
        en, el = en + ".", el + "."
    return o.model_copy(update={"summary_en": en, "summary_el": el})
