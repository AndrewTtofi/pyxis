"""The weekly brief: the short Monday-morning note Pyxis sends the owner.

Deterministic and bilingual (EN/EL). It reads the same numbers as the rest of the app (the
forecast with the approved plan applied, Jinius invoices and bills, pending proposals, the Smart
Nicosia signal and the VAT estimate) and turns them into a few warm, specific paragraphs.
Sections with nothing to say are left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from datetime import date as Day  # field names below shadow `date`
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import sources
from app.agents.text import MONTHS_EN, day, eur
from app.demo.scenario import build_scenario
from app.forecast import service
from app.forecast.engine import Event, Forecast
from app.integrations.jinius.base import InvoiceStatus
from app.models import BusinessProfile, PlanAdjustment, Proposal

Lang = Literal["en", "el"]
Tone = Literal["in", "out", "neutral", "deadline", "positive", "shortfall"]

WEEKS_AHEAD = 2  # the selector offers this week plus two more
DELIVERY_TIME = "07:00"
BIG_BILL_CENTS = 100_000  # bills from €1,000 are worth a mention in "Coming up"

WEEKDAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAYS_EL = ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή"]
# Accusative month names ("τον Φεβρουάριο").
MONTHS_EL_ACC = [
    "Ιανουάριο",
    "Φεβρουάριο",
    "Μάρτιο",
    "Απρίλιο",
    "Μάιο",
    "Ιούνιο",
    "Ιούλιο",
    "Αύγουστο",
    "Σεπτέμβριο",
    "Οκτώβριο",
    "Νοέμβριο",
    "Δεκέμβριο",
]
GREEK_NAMES = {"Maria": "Μαρία"}  # the demo owner, as she'd write her name in Greek
QUARTERS_EL = {"1": "Α΄", "2": "Β΄", "3": "Γ΄", "4": "Δ΄"}

# Forecast labels as the owner would say them.
LABELS = {
    "payroll": ("Salaries", "Μισθοδοσία"),
    "rent": ("Rent", "Ενοίκιο"),
    "owner drawings": ("Owner drawings", "Αναλήψεις ιδιοκτήτη"),
    "jcc terminal fees": ("JCC terminal fees", "Χρεώσεις τερματικού JCC"),
    "social insurance & ghs contributions": (
        "Social insurance and GHS",
        "Κοινωνικές ασφαλίσεις και ΓεΣΥ",
    ),
    "eac electricity": ("Electricity (EAC)", "Ρεύμα (ΑΗΚ)"),
    "water board of nicosia": ("Water Board of Nicosia", "Νερό (Συμβούλιο Υδατοπρομήθειας)"),
    "13th salary (cyprus custom)": ("13th salary", "13ος μισθός"),
    "bank of cyprus working-capital loan": (
        "Bank of Cyprus working-capital loan",
        "Δάνειο κεφαλαίου κίνησης, Τράπεζα Κύπρου",
    ),
}
BILL_DESCRIPTIONS_EL = {
    "bi-weekly flour": "αλεύρι δύο εβδομάδων",
    "weekly dairy": "γαλακτοκομικά της εβδομάδας",
    "oven deck service": "συντήρηση φούρνου",
    "christmas boxes": "χριστουγεννιάτικα κουτιά",
    "quarterly bulk order: flour, semolina, sugar": (
        "τριμηνιαία παραγγελία: αλεύρι, σιμιγδάλι, ζάχαρη"
    ),
}


# --- Response models -------------------------------------------------------------------
class BriefItem(BaseModel):
    text: str
    when: str | None = None
    date: Day | None = None
    amount_cents: int | None = None
    amount: str | None = None
    detail: str | None = None
    tone: Tone = "neutral"


class BriefLink(BaseModel):
    href: str
    label: str


class BriefSection(BaseModel):
    id: str
    title: str
    items: list[BriefItem]
    note: str | None = None
    link: BriefLink | None = None


class BriefWeek(BaseModel):
    offset: int
    start: date
    end: date
    send_date: date
    label: str
    range: str
    sent: bool


class BriefDelivery(BaseModel):
    enabled: bool
    weekday: int
    weekday_label: str
    time: str
    channel: Literal["email"] = "email"
    email: str | None
    summary: str


class BriefHeadline(BaseModel):
    status: Literal["short", "covered"]
    balance_cents: int
    week_end_balance_cents: int
    gap_cents: int
    first_negative_date: date | None
    lowest_cents: int
    lowest_date: date
    baseline_gap_cents: int
    pending_count: int


class BriefOut(BaseModel):
    lang: Lang
    today: date
    business_name: str
    owner_name: str
    week: BriefWeek
    weeks: list[BriefWeek]
    subject: str
    preheader: str
    greeting: str
    intro: list[str]
    sections: list[BriefSection]
    signoff: list[str]
    footer: str
    delivery: BriefDelivery
    headline: BriefHeadline


# --- Small text helpers ----------------------------------------------------------------
def _t(lang: Lang, en: str, el: str) -> str:
    return el if lang == "el" else en


def weekday_name(d: date | int, lang: Lang) -> str:
    i = d if isinstance(d, int) else d.weekday()
    return (WEEKDAYS_EL if lang == "el" else WEEKDAYS_EN)[i]


def long_day(d: date, lang: Lang) -> str:
    """'Monday 30 November' / 'Δευτέρα 30 Νοεμβρίου'."""
    return f"{weekday_name(d, lang)} {day(d, lang)}"


def day_range(a: date, b: date, lang: Lang) -> str:
    if a == b:
        return day(a, lang)
    word = _t(lang, "to", "έως")
    if a.month == b.month and a.year == b.year:
        return f"{a.day} {word} {day(b, lang)}"
    return f"{day(a, lang)} {word} {day(b, lang)}"


def month_name(d: date, lang: Lang) -> str:
    return MONTHS_EL_ACC[d.month - 1] if lang == "el" else MONTHS_EN[d.month - 1]


def signed(cents: int, lang: Lang) -> str:
    return ("+" if cents > 0 else "") + eur(cents, lang)


def days_text(n: int, lang: Lang) -> str:
    if lang == "el":
        return "1 μέρα" if n == 1 else f"{n} μέρες"
    return "1 day" if n == 1 else f"{n} days"


def vat_period(period: str, lang: Lang) -> str:
    """'2026-Q4' -> 'Q4 2026' / 'Δ΄ τριμήνου 2026'."""
    year, _, q = period.partition("-Q")
    if not q:
        return period
    return f"{QUARTERS_EL.get(q, q)} τριμήνου {year}" if lang == "el" else f"Q{q} {year}"


# --- Inputs ------------------------------------------------------------------------------
@dataclass
class Who:
    business_name: str
    owner_name: str
    language: Lang | None
    email: str | None
    brief_enabled: bool
    brief_weekday: int


def business_profile(db: Session, today: date, lang: Lang) -> Who:
    profile = None
    try:
        profile = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    except SQLAlchemyError:  # table not migrated yet: fall back to the demo business
        db.rollback()
    biz = build_scenario(today).business
    if not sources.is_demo_now("business"):  # real data: never the demo bakery's names
        biz = {"name": "", "name_el": "", "owner": ""}
    fallback_name = biz["name_el"] if lang == "el" else biz["name"]
    if profile is None:
        return Who(fallback_name, biz["owner"], None, None, True, 0)
    language = profile.language if profile.language in ("en", "el") else None
    return Who(
        business_name=profile.name or fallback_name,
        owner_name=(profile.owner_name or biz["owner"]).split(" ")[0],
        language=language,  # type: ignore[arg-type]
        email=profile.email or None,
        brief_enabled=bool(profile.brief_enabled),
        brief_weekday=int(profile.brief_weekday or 0) % 7,
    )


def profile_language(db: Session, today: date) -> Lang:
    return business_profile(db, today, "en").language or "en"


@dataclass
class Window:
    offset: int
    monday: date
    start: date  # first day covered (today for the current week)
    end: date
    send_date: date


def window(today: date, offset: int, weekday: int) -> Window:
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=offset)
    # Monday briefs arrive on the Monday; any other day means "the week ahead", sent before it.
    send = monday if weekday == 0 else monday - timedelta(days=7 - weekday)
    return Window(offset, monday, max(today, monday), monday + timedelta(days=6), send)


def default_offset(today: date, weekday: int) -> int:
    """The next brief to arrive (today's, if today is delivery day)."""
    for k in range(WEEKS_AHEAD + 1):
        if window(today, k, weekday).send_date >= today:
            return k
    return 0


def week_label(w: Window, today: date, lang: Lang) -> str:
    if w.offset == 0:
        return _t(lang, "This week", "Αυτή την εβδομάδα")
    if w.offset == 1:
        return _t(lang, "Next week", "Την επόμενη εβδομάδα")
    return _t(lang, f"Week of {day(w.monday)}", f"Εβδομάδα {day(w.monday, 'el')}")


def brief_week(w: Window, today: date, lang: Lang) -> BriefWeek:
    return BriefWeek(
        offset=w.offset,
        start=w.monday,
        end=w.end,
        send_date=w.send_date,
        label=week_label(w, today, lang),
        range=day_range(w.monday, w.end, lang),
        sent=w.send_date < today,
    )


# --- Event wording ---------------------------------------------------------------------
def event_label(e: Event, inputs: service.Inputs, lang: Lang) -> str:
    kind, _, ref = e.source.partition(":")
    if kind == "invoice":
        inv = next((i for i in inputs.invoices if i.invoice_id == ref), None)
        if inv:
            return f"{inv.customer_name}, {_t(lang, 'invoice', 'τιμολόγιο')} {inv.number}"
    if kind == "bill":
        bill = next((b for b in inputs.bills if b.bill_id == ref), None)
        if bill:
            desc = bill.description
            if lang == "el":
                desc = BILL_DESCRIPTIONS_EL.get(desc.lower(), desc)
            if lang == "el":
                desc = desc[:1].lower() + desc[1:]
            return f"{bill.supplier_name}: {desc}"
    if kind == "vat":
        return _t(lang, f"VAT for {vat_period(ref, 'en')}", f"ΦΠΑ {vat_period(ref, 'el')}")
    known = LABELS.get(e.label.lower())
    if known:
        return known[1] if lang == "el" else known[0]
    if e.category == "supplier":
        return f"{e.label} ({_t(lang, 'regular order', 'τακτική παραγγελία')})"
    return e.label


def event_item(e: Event, inputs: service.Inputs, lang: Lang, tone: Tone | None = None) -> BriefItem:
    return BriefItem(
        text=event_label(e, inputs, lang),
        when=long_day(e.date, lang),
        date=e.date,
        amount_cents=e.amount_cents,
        amount=signed(e.amount_cents, lang),
        tone=tone or ("in" if e.amount_cents > 0 else "out"),
    )


def balance_on(fc: Forecast, d: date) -> int:
    """End-of-day balance on `d` (the opening balance for days before the forecast starts)."""
    key = d.isoformat()
    if d < fc.start:
        return fc.opening_balance_cents
    for p in fc.points:
        if p["date"] == key:
            return p["balance_cents"]
    return fc.points[-1]["balance_cents"]


# --- Composer --------------------------------------------------------------------------
def compose(
    db: Session,
    inputs: service.Inputs,
    offset: int | None,
    lang: Lang,
) -> BriefOut:
    today = inputs.today
    who = business_profile(db, today, lang)
    weekday = who.brief_weekday
    offset = default_offset(today, weekday) if offset is None else offset
    w = window(today, offset, weekday)

    adj = service.adjustments_from_db(db, inputs)
    current = service.run(inputs, adj)
    baseline_adj = getattr(service, "baseline_adjustments", None)
    baseline = service.run(
        inputs,
        baseline_adj(db, inputs)
        if baseline_adj
        else service.Adjustments(revenue_uplift=dict(inputs.revenue_uplift)),
    )
    proposals = [
        p
        for p in db.scalars(select(Proposal).order_by(Proposal.id.asc())).all()
        if p.status != "expired"
    ]
    pending = [p for p in proposals if p.status == "proposed"]
    vat_reserved = {
        r.ref_id
        for r in db.scalars(
            select(PlanAdjustment).where(
                PlanAdjustment.active.is_(True), PlanAdjustment.kind == "vat_reserve"
            )
        ).all()
    }

    start_balance = (
        inputs.opening_balance_cents if offset == 0 else balance_on(current, w.start - timedelta(1))
    )
    end_balance = balance_on(current, w.end)
    gap = current.gap_cents
    short = gap > 0
    first_neg = current.first_negative_date

    sections = [
        s
        for s in (
            _decisions(pending, lang),
            _this_week(current, inputs, w, end_balance, lang),
            _late_payers(inputs, adj, pending, w, lang),
            _coming_up(current, inputs, adj, vat_reserved, w, lang),
            _good_news(inputs, w, lang),
        )
        if s is not None
    ]

    intro = _intro(
        lang=lang,
        offset=offset,
        start_balance=start_balance,
        current=current,
        baseline=baseline,
        pending=len(pending),
    )
    subject = _subject(lang, short, gap, first_neg, len(pending))
    preheader = intro[0]

    return BriefOut(
        lang=lang,
        today=today,
        business_name=who.business_name,
        owner_name=GREEK_NAMES.get(who.owner_name, who.owner_name)
        if lang == "el"
        else who.owner_name,
        week=brief_week(w, today, lang),
        weeks=[brief_week(window(today, k, weekday), today, lang) for k in range(WEEKS_AHEAD + 1)],
        subject=subject,
        preheader=preheader,
        greeting=_t(
            lang,
            f"Good morning {who.owner_name},",
            f"Καλημέρα {GREEK_NAMES.get(who.owner_name, who.owner_name)},",
        )
        if who.owner_name
        else _t(lang, "Good morning,", "Καλημέρα,"),
        intro=intro,
        sections=sections,
        signoff=[
            _t(lang, "Have a good week,", "Καλή εβδομάδα,"),
            _t(lang, "Pyxis, your finance assistant", "Pyxis, η οικονομική σας βοηθός"),
        ],
        footer=_t(
            lang,
            f"Based on your Bank of Cyprus account, your Jinius invoices and bills, and Pyxis's "
            f"90-day forecast as of {day(today)}. Nothing is paid or sent without your approval.",
            f"Με βάση τον λογαριασμό σας στην Τράπεζα Κύπρου, τα τιμολόγια και τους λογαριασμούς "
            f"σας στο Jinius και την πρόβλεψη 90 ημερών της Pyxis στις {day(today, 'el')}. "
            f"Τίποτα δεν πληρώνεται ούτε στέλνεται χωρίς την έγκρισή σας.",
        ),
        delivery=_delivery(who, lang),
        headline=BriefHeadline(
            status="short" if short else "covered",
            balance_cents=start_balance,
            week_end_balance_cents=end_balance,
            gap_cents=gap,
            first_negative_date=first_neg,
            lowest_cents=current.lowest_balance_cents,
            lowest_date=current.lowest_date,
            baseline_gap_cents=baseline.gap_cents,
            pending_count=len(pending),
        ),
    )


def _subject(lang: Lang, short: bool, gap: int, first_neg: date | None, n: int) -> str:
    if short and first_neg:
        month = month_name(first_neg, lang)
        if n:
            en = "one decision" if n == 1 else f"{n} decisions"
            el = "μία απόφαση" if n == 1 else f"{n} αποφάσεις"
            return _t(
                lang,
                f"Your week ahead: {en} to close a {eur(gap)} gap in {month}",
                f"Η εβδομάδα σας: {el} για να καλυφθεί κενό {eur(gap, 'el')} τον {month}",
            )
        return _t(
            lang,
            f"Your week ahead: a {eur(gap)} gap to close in {month}",
            f"Η εβδομάδα σας: κενό {eur(gap, 'el')} τον {month} που θέλει λύση",
        )
    if n:
        en = "one thing" if n == 1 else f"{n} things"
        el = "ένα θέμα" if n == 1 else f"{n} θέματα"
        return _t(
            lang,
            f"Your week ahead: covered for 90 days, {en} to approve",
            f"Η εβδομάδα σας: καλυμμένοι για 90 μέρες, {el} για έγκριση",
        )
    return _t(
        lang,
        "Your week ahead: covered for the next 90 days",
        "Η εβδομάδα σας: καλυμμένοι για τις επόμενες 90 μέρες",
    )


def _intro(
    *,
    lang: Lang,
    offset: int,
    start_balance: int,
    current: Forecast,
    baseline: Forecast,
    pending: int,
) -> list[str]:
    if offset == 0:
        opening = _t(
            lang,
            f"You have {eur(start_balance)} in the bank today.",
            f"Σήμερα έχετε {eur(start_balance, 'el')} στην τράπεζα.",
        )
    else:
        opening = _t(
            lang,
            f"You should start the week with about {eur(start_balance)} in the bank.",
            f"Η εβδομάδα αναμένεται να ξεκινήσει με περίπου {eur(start_balance, 'el')} "
            f"στην τράπεζα.",
        )
    paras: list[str] = []
    gap, first_neg = current.gap_cents, current.first_negative_date
    if gap > 0 and first_neg:
        low = current.lowest_date
        paras.append(
            opening
            + " "
            + _t(
                lang,
                f"On current numbers, your cash runs out on {day(first_neg)}. When money is tightest, "
                f"on {day(low)}, you'd be {eur(gap)} short.",
                f"Με τα σημερινά δεδομένα, τα μετρητά τελειώνουν στις {day(first_neg, 'el')} και "
                f"όταν τα χρήματα είναι πιο λίγα, στις {day(low, 'el')}, θα σας λείπουν {eur(gap, 'el')}.",
            )
        )
        follow = []
        if baseline.gap_cents > gap:
            follow.append(
                _t(
                    lang,
                    f"The steps you've already approved cut that gap from "
                    f"{eur(baseline.gap_cents)}.",
                    f"Οι κινήσεις που έχετε ήδη εγκρίνει μείωσαν το κενό από "
                    f"{eur(baseline.gap_cents, 'el')}.",
                )
            )
        if pending:
            follow.append(
                _t(
                    lang,
                    "There's one decision below that helps."
                    if pending == 1
                    else f"There are {pending} decisions below that help.",
                    "Παρακάτω θα βρείτε μία απόφαση που βοηθά."
                    if pending == 1
                    else f"Παρακάτω θα βρείτε {pending} αποφάσεις που βοηθούν.",
                )
            )
        else:
            follow.append(
                _t(
                    lang,
                    "Open your plan and Pyxis will suggest how to close it.",
                    "Ανοίξτε το πλάνο σας και η Pyxis θα προτείνει πώς να καλυφθεί.",
                )
            )
        paras.append(" ".join(follow))
    else:
        low, low_day = current.lowest_balance_cents, current.lowest_date
        paras.append(
            opening
            + " "
            + _t(
                lang,
                f"Good news: you're covered for the next 90 days. Cash is at its lowest on "
                f"{day(low_day)}, at {eur(low)}.",
                f"Καλά νέα: τα μετρητά σας επαρκούν για τις επόμενες 90 μέρες. Το χαμηλότερο "
                f"σημείο είναι στις {day(low_day, 'el')}, με {eur(low, 'el')}.",
            )
        )
        if baseline.gap_cents > 0:
            paras.append(
                _t(
                    lang,
                    f"That's thanks to the plan you approved: without it you'd have been "
                    f"{eur(baseline.gap_cents)} short.",
                    f"Αυτό οφείλεται στο πλάνο που εγκρίνατε: χωρίς αυτό θα σας έλειπαν "
                    f"{eur(baseline.gap_cents, 'el')}.",
                )
            )
    return paras


DECISION_DETAIL = {
    "payments.batch": (
        "One approval pays these suppliers on time.",
        "Με μία έγκριση πληρώνονται έγκαιρα όλοι μαζί.",
    ),
    "compliance.vat_reserve": (
        "Keeps the VAT money aside so it isn't spent by accident.",
        "Κρατά τα χρήματα του ΦΠΑ στην άκρη, για να μην ξοδευτούν.",
    ),
}


def _decisions(pending: list[Proposal], lang: Lang) -> BriefSection | None:
    if not pending:
        return None
    items = []
    for p in pending:
        if p.kind == "financing.offer":
            detail = _t(
                lang,
                "Closes the gap, with a small cushion to spare.",
                "Καλύπτει το κενό, με ένα μικρό περιθώριο ασφαλείας.",
            )
        elif p.impact_cents > 0:
            detail = _t(
                lang,
                f"Leaves you {eur(p.impact_cents)} more when money is tightest.",
                f"Σας αφήνει {eur(p.impact_cents, 'el')} περισσότερα όταν τα χρήματα είναι πιο λίγα.",
            )
        else:
            en, el = DECISION_DETAIL.get(
                p.kind, ("Keeps your plan on track.", "Κρατά το πλάνο σας σε τάξη.")
            )
            detail = _t(lang, en, el)
        items.append(
            BriefItem(
                text=(p.title_el or p.title) if lang == "el" else p.title,
                detail=detail,
                amount_cents=p.impact_cents if p.impact_cents > 0 else None,
                amount=signed(p.impact_cents, lang) if p.impact_cents > 0 else None,
                tone="positive" if p.impact_cents > 0 else "neutral",
            )
        )
    return BriefSection(
        id="decisions",
        title=_t(lang, "Needs your decision", "Χρειάζεται η απόφασή σας"),
        items=items,
        note=_t(
            lang,
            "Nothing happens until you approve it.",
            "Τίποτα δεν γίνεται χωρίς την έγκρισή σας.",
        ),
        link=BriefLink(
            href="/agents",
            label=_t(lang, "Review and approve", "Ελέγξτε και εγκρίνετε"),
        ),
    )


def _this_week(
    fc: Forecast, inputs: service.Inputs, w: Window, end_balance: int, lang: Lang
) -> BriefSection | None:
    events = [e for e in fc.events if w.start <= e.date <= w.end]
    if not events:
        return None
    sales = [e for e in events if e.category in ("card_sales", "cash_deposit")]
    others = [e for e in events if e.category not in ("card_sales", "cash_deposit")]
    money_in = [e for e in others if e.amount_cents > 0]
    money_out = sorted((e for e in others if e.amount_cents < 0), key=lambda e: e.date)
    items: list[BriefItem] = []
    if sales:
        total = sum(e.amount_cents for e in sales)
        items.append(
            BriefItem(
                text=_t(lang, "Card and cash sales (expected)", "Πωλήσεις με κάρτα και μετρητά"),
                when=day_range(w.start, w.end, lang),
                amount_cents=total,
                amount=signed(total, lang),
                detail=_t(
                    lang,
                    "Forecast from your sales over recent months.",
                    "Εκτίμηση με βάση τις πωλήσεις των τελευταίων μηνών.",
                ),
                tone="in",
            )
        )
    items += [event_item(e, inputs, lang) for e in money_in]
    items += [event_item(e, inputs, lang) for e in money_out]
    total_in = sum(e.amount_cents for e in events if e.amount_cents > 0)
    total_out = -sum(e.amount_cents for e in events if e.amount_cents < 0)
    note = _t(
        lang,
        f"In all, about {eur(total_in)} comes in and {eur(total_out)} goes out, so you'd end the "
        f"week with around {eur(end_balance)}.",
        f"Συνολικά μπαίνουν περίπου {eur(total_in, 'el')} και βγαίνουν {eur(total_out, 'el')}, "
        f"οπότε η εβδομάδα κλείνει γύρω στα {eur(end_balance, 'el')}.",
    )
    return BriefSection(
        id="week",
        title=_t(lang, "This week", "Αυτή την εβδομάδα"),
        items=items,
        note=note,
        link=BriefLink(
            href="/cashflow", label=_t(lang, "See the cash flow", "Δείτε τις ταμειακές ροές")
        ),
    )


def _late_payers(
    inputs: service.Inputs,
    adj: service.Adjustments,
    pending: list[Proposal],
    w: Window,
    lang: Lang,
) -> BriefSection | None:
    waiting = {p.dedupe_key for p in pending if p.kind == "collections.reminder"}
    items = []
    for inv in sorted(
        (i for i in inputs.invoices if i.status == InvoiceStatus.OVERDUE), key=lambda i: i.due_date
    ):
        expected = adj.collections.get(inv.invoice_id)
        if expected and expected < w.start:
            continue  # chased and expected in before this week: the forecast counts it as paid
        late = (w.start - inv.due_date).days
        status = _t(lang, f"{days_text(late, 'en')} late.", f"Καθυστερεί {days_text(late, 'el')}.")
        if expected:
            nxt = _t(
                lang,
                f"Reminder sent, expected around {day(expected)}.",
                f"Στάλθηκε υπενθύμιση, αναμένεται γύρω στις {day(expected, 'el')}.",
            )
        elif f"collections:{inv.invoice_id}" in waiting:
            nxt = _t(
                lang,
                "A reminder is ready for your approval.",
                "Μια υπενθύμιση περιμένει την έγκρισή σας.",
            )
        else:
            nxt = _t(lang, "Not chased yet.", "Δεν έχει σταλεί υπενθύμιση ακόμα.")
        items.append(
            BriefItem(
                text=f"{inv.customer_name}, {_t(lang, 'invoice', 'τιμολόγιο')} {inv.number}",
                when=_t(lang, f"Due {day(inv.due_date)}", f"Έληγε {day(inv.due_date, 'el')}"),
                date=inv.due_date,
                amount_cents=inv.amount_cents,
                amount=eur(inv.amount_cents, lang),
                detail=f"{status} {nxt}",
                tone="deadline",
            )
        )
    if not items:
        return None
    total = sum(i.amount_cents or 0 for i in items)
    return BriefSection(
        id="late",
        title=_t(lang, "Late payers", "Πελάτες που αργούν"),
        items=items,
        note=_t(
            lang,
            f"{eur(total)} is owed to you in late invoices.",
            f"Σας χρωστούν {eur(total, 'el')} σε ληξιπρόθεσμα τιμολόγια.",
        ),
        link=BriefLink(href="/invoices", label=_t(lang, "See invoices", "Δείτε τα τιμολόγια")),
    )


def _coming_up(
    fc: Forecast,
    inputs: service.Inputs,
    adj: service.Adjustments,
    vat_reserved: set[str | None],
    w: Window,
    lang: Lang,
) -> BriefSection | None:
    items: list[BriefItem] = []
    later = [e for e in fc.events if e.date > w.end]

    if fc.vat:
        due = date.fromisoformat(fc.vat["due"])
        if due > w.end:
            amount = fc.vat["amount_cents"]
            reserved = fc.vat["period"] in vat_reserved
            period = vat_period(fc.vat["period"], lang)
            items.append(
                BriefItem(
                    text=_t(lang, f"VAT return for {period}", f"Δήλωση ΦΠΑ {period}"),
                    when=_t(lang, f"Due {day(due)}", f"Έως {day(due, 'el')}"),
                    date=due,
                    amount_cents=-amount,
                    amount=eur(-amount, lang),
                    detail=_t(
                        lang,
                        "Estimated. You've already set this aside."
                        if reserved
                        else "Estimated from your sales this quarter.",
                        "Εκτίμηση. Το ποσό είναι ήδη δεσμευμένο."
                        if reserved
                        else "Εκτίμηση με βάση τις πωλήσεις του τριμήνου.",
                    ),
                    tone="deadline",
                )
            )
    for e in later:
        if e.category == "payroll_13th":
            item = event_item(e, inputs, lang, tone="deadline")
            item.detail = _t(
                lang,
                "Paid ahead of the December salaries, as is customary in Cyprus.",
                "Πληρώνεται πριν από τους μισθούς Δεκεμβρίου, όπως συνηθίζεται στην Κύπρο.",
            )
            items.append(item)
        elif e.category == "bill" and -e.amount_cents >= BIG_BILL_CENTS:
            item = event_item(e, inputs, lang, tone="deadline")
            ref = e.source.partition(":")[2]
            bill = next((b for b in inputs.bills if b.bill_id == ref), None)
            if bill and ref in adj.bill_dates and adj.bill_dates[ref] != bill.due_date:
                item.detail = _t(
                    lang,
                    f"Moved from {day(bill.due_date)}, within the supplier's terms.",
                    f"Μεταφέρθηκε από τις {day(bill.due_date, 'el')}, εντός των όρων του "
                    f"προμηθευτή.",
                )
            items.append(item)
        elif e.category == "financing":
            item = event_item(e, inputs, lang, tone="positive")
            item.detail = _t(
                lang, "The loan you approved lands.", "Πιστώνεται το δάνειο που εγκρίνατε."
            )
            items.append(item)

    if fc.first_negative_date and fc.first_negative_date > w.end:
        items.append(
            BriefItem(
                text=_t(lang, "Cash runs short", "Τα μετρητά δεν φτάνουν"),
                when=long_day(fc.first_negative_date, lang),
                date=fc.first_negative_date,
                amount_cents=-fc.gap_cents,
                amount=eur(-fc.gap_cents, lang),
                detail=_t(
                    lang,
                    f"{eur(fc.gap_cents)} short when money is tightest, on {day(fc.lowest_date)}.",
                    f"Λείπουν {eur(fc.gap_cents, 'el')} όταν τα χρήματα είναι πιο λίγα, στις "
                    f"{day(fc.lowest_date, 'el')}.",
                ),
                tone="shortfall",
            )
        )

    horizon = w.end + timedelta(days=21)
    for sig in inputs.signals:
        if sig.uplift < 0 and w.start <= sig.start <= horizon:
            drop = round(-sig.uplift * 100)
            items.append(
                BriefItem(
                    text=sig.name_el if lang == "el" else sig.name,
                    when=day_range(sig.start, sig.end, lang),
                    date=sig.start,
                    detail=_t(
                        lang,
                        f"Fewer people on the street; sales may dip by about {drop}%.",
                        f"Λιγότερος κόσμος στον δρόμο· οι πωλήσεις ίσως πέσουν γύρω στο {drop}%.",
                    ),
                    tone="neutral",
                )
            )

    if not items:
        return None
    items.sort(key=lambda i: i.date or w.end)
    return BriefSection(
        id="coming",
        title=_t(lang, "Coming up", "Τι έρχεται"),
        items=items[:6],
    )


def _good_news(inputs: service.Inputs, w: Window, lang: Lang) -> BriefSection | None:
    horizon = w.end + timedelta(days=14)
    items = []
    for sig in inputs.signals:
        if sig.uplift <= 0 or sig.end < w.start or sig.start > horizon:
            continue
        lift = round(sig.uplift * 100)
        footfall = sig.footfall_index - 100
        running = sig.start <= w.start
        items.append(
            BriefItem(
                text=sig.name_el if lang == "el" else sig.name,
                when=day_range(sig.start, sig.end, lang),
                date=sig.start,
                detail=_t(
                    lang,
                    f"{'Still on: f' if running else 'F'}ootfall in the centre should be about "
                    f"{footfall}% above normal, and we expect your sales to rise by around "
                    f"{lift}%. Worth baking a little extra.",
                    f"{'Συνεχίζεται: η' if running else 'Η'} κίνηση στο κέντρο αναμένεται περίπου "
                    f"{footfall}% πάνω από το κανονικό και υπολογίζουμε ότι οι πωλήσεις σας θα "
                    f"αυξηθούν γύρω στο {lift}%. Αξίζει να ψήσετε λίγο παραπάνω.",
                ),
                tone="positive",
            )
        )
    if not items:
        return None
    return BriefSection(id="good", title=_t(lang, "Good news", "Καλά νέα"), items=items[:3])


def _delivery(who: Who, lang: Lang) -> BriefDelivery:
    wd = weekday_name(who.brief_weekday, lang)
    if not who.brief_enabled:
        summary = _t(
            lang,
            "The weekly brief is switched off. You can turn it on in Settings.",
            "Η εβδομαδιαία ενημέρωση είναι απενεργοποιημένη. Μπορείτε να την ενεργοποιήσετε "
            "από τις Ρυθμίσεις.",
        )
    elif who.email:
        summary = _t(
            lang,
            f"Arrives every {wd} at {DELIVERY_TIME}, by email to {who.email}.",
            f"Φτάνει κάθε {wd} στις {DELIVERY_TIME}, με email στο {who.email}.",
        )
    else:
        summary = _t(
            lang,
            f"Arrives every {wd} at {DELIVERY_TIME} by email, once you add your address in "
            f"Settings.",
            f"Φτάνει κάθε {wd} στις {DELIVERY_TIME} με email, μόλις προσθέσετε τη διεύθυνσή σας "
            f"στις Ρυθμίσεις.",
        )
    return BriefDelivery(
        enabled=who.brief_enabled,
        weekday=who.brief_weekday,
        weekday_label=wd,
        time=DELIVERY_TIME,
        email=who.email,
        summary=summary,
    )


# --- Plain text --------------------------------------------------------------------------
def to_text(b: BriefOut) -> str:
    lines = [f"{_t(b.lang, 'Subject', 'Θέμα')}: {b.subject}", "", b.greeting, ""]
    for para in b.intro:
        lines += [para, ""]
    for s in b.sections:
        lines += [s.title, "-" * len(s.title)]
        for it in s.items:
            head = it.text
            if it.amount:
                head += f": {it.amount}"
            if it.when:
                head += f" ({it.when})"
            lines.append(f"- {head}")
            if it.detail:
                lines.append(f"  {it.detail}")
        if s.note:
            lines.append(s.note)
        lines.append("")
    lines += b.signoff
    lines += ["", b.footer]
    return "\n".join(lines) + "\n"
