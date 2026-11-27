"""Next best actions: a ranked list of concrete steps that put this customer's money to work
through Bank of Cyprus, Jinius and JCC, each computed from the engines the pages already use.

Rules (docs/why-boc-and-jinius.md):
- The customer's benefit comes first. Every action says what it is worth to them in euro (or, for
  a pure convenience such as a payroll run, what it saves them doing).
- Free fixes before loans: the bridge is offered only once the Financing agent has proposed it
  (it waits for the free fixes), and the growth loan ranks below any free fix still waiting.
- No loan without a reason: no bridge without a remaining gap, no growth loan unless the plan
  pays for itself (coverage, payback inside the term, positive year one).
- Each action calls an existing endpoint (the owner's tap, which audits it) or links to a page.
  The paths are the assistant's allow-list (`web/components/assistant/assistant-panel.tsx`).

Score = benefit (log of euro, weighted by kind) + urgency (days to the due date) + fit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.actions import b2c
from app.agents import banking, orchestrator
from app.agents.orchestrator import ACTION_AGENTS, AGENTS, OFF_PLAN_KINDS
from app.agents.text import MONTHS_EL, MONTHS_EN, day, eur
from app.config import get_settings
from app.growth.plan import Assumptions, GrowthPlan
from app.integrations.bank.base import BankClient
from app.integrations.factory import get_offers_provider
from app.integrations.jinius.base import JiniusClient, JiniusUnavailable
from app.jinius_hub import invites, shop
from app.models import PersonalState, Proposal
from app.personal import engine as personal
from app.routers.bank import active_connection

Partner = Literal["boc", "jinius", "jcc", "city"]
BenefitKind = Literal["gap", "year", "sooner", "monthly", "none"]
Pair = tuple[str, str]  # (en, el)

KIND_WEIGHT: dict[str, float] = {
    "gap": 1.0,
    "year": 1.0,
    "sooner": 0.5,
    "monthly": 0.0,
    "none": 0.0,
}
# Fit points: what kind of help this is for the customer right now.
FIT = {
    "free_fix": 40.0,  # closes part of a forecast shortfall at no cost
    "plan": 40.0,
    "bridge": 35.0,  # closes what's left of the shortfall, after the free fixes
    "growth_loan": 20.0,
    "funding": 18.0,  # the Funding agent: finance a big purchase and keep the cash working
    "idle_cash": 20.0,
    "batch": 15.0,
    "payroll": 15.0,
    "standing_order": 20.0,  # a goal funded every month beats a one-off bill
    "einvoice": 10.0,
    "shop": 10.0,
    "tender": 10.0,
    "utility": 10.0,
    "round_up": 8.0,
    "invite": 8.0,
    "bill": 6.0,
    "invest": 5.0,
    "inventory": 12.0,  # equipment and stock needs (app/inventory): free fixes and timed payments
    **b2c.FIT,  # staff get Pyxis free; home and car goals (app/actions/b2c.py)
}
LOANS_AFTER_FIXES = 25.0  # a loan ranks below any free fix still waiting
MIN_COVERAGE = 1.5  # the growth loan must be well covered by the extra cash
SIGNAL_WINDOW = 21  # days: "open the shop before the Christmas market"
MAX_TENDERS = 2
MAX_UTILITIES = 2


@dataclass
class Candidate:
    id: str
    partner: Partner
    kind: str
    title: Pair
    why: Pair
    cta: Pair
    done: Pair
    benefit_cents: int = 0
    benefit_kind: BenefitKind = "none"
    benefit_label: Pair | None = None
    due: date | None = None
    fit_adjust: float = 0.0
    method: str | None = "POST"
    path: str | None = None
    body: dict[str, Any] | None = None
    href: str | None = None
    amount_cents: int | None = None  # money the action moves (shown in the confirm step)
    extra: dict[str, Any] = field(default_factory=dict)


class ScoreParts(BaseModel):
    benefit: float
    urgency: float
    fit: float


class NextAction(BaseModel):
    id: str
    partner: Partner
    kind: str
    title: str
    why: str
    cta: str
    done: str
    benefit_cents: int
    benefit_kind: BenefitKind
    benefit_label: str
    due_date: date | None
    score: float
    score_parts: ScoreParts
    method: str | None
    path: str | None
    body: dict[str, Any] | None
    href: str | None
    amount_cents: int | None


class NextActionsOut(BaseModel):
    workspace: Literal["business", "personal"]
    lang: Literal["en", "el"]
    today: date
    actions: list[NextAction]
    total: int  # before the limit


# ---- Scoring --------------------------------------------------------------------------------
def score(c: Candidate, today: date) -> ScoreParts:
    w = KIND_WEIGHT[c.benefit_kind]
    benefit = 10 * math.log10(1 + max(0, c.benefit_cents) / 100) * w
    urgency = 0.0
    if c.due is not None:
        d = (c.due - today).days
        urgency = 30.0 if d <= 2 else max(0.0, 30.0 - d)
    return ScoreParts(
        benefit=round(benefit, 1), urgency=round(urgency, 1), fit=FIT[c.kind] + c.fit_adjust
    )


def _label(c: Candidate, lang: str) -> str:
    if c.benefit_label:
        return c.benefit_label[1 if lang == "el" else 0]
    e = eur(c.benefit_cents, lang)
    if c.benefit_kind == "gap":
        return f"+{e} στο χαμηλότερο σημείο" if lang == "el" else f"+{e} at the low point"
    if c.benefit_kind == "year":
        return f"{e} τον χρόνο" if lang == "el" else f"{e} a year"
    return ""


def localise(cands: list[Candidate], today: date, lang: str) -> list[NextAction]:
    i = 1 if lang == "el" else 0
    out = []
    for c in cands:
        parts = score(c, today)
        out.append(
            NextAction(
                id=c.id,
                partner=c.partner,
                kind=c.kind,
                title=c.title[i],
                why=c.why[i],
                cta=c.cta[i],
                done=c.done[i],
                benefit_cents=c.benefit_cents,
                benefit_kind=c.benefit_kind,
                benefit_label=_label(c, lang),
                due_date=c.due,
                score=round(parts.benefit + parts.urgency + parts.fit, 1),
                score_parts=parts,
                method=c.method if c.path else None,
                path=c.path,
                body=c.body,
                href=c.href,
                amount_cents=c.amount_cents,
            )
        )
    out.sort(key=lambda a: (-a.score, a.id))
    return out


MONTHS_EL_ACC = [
    "Ιανουάριο", "Φεβρουάριο", "Μάρτιο", "Απρίλιο", "Μάιο", "Ιούνιο", "Ιούλιο", "Αύγουστο",
    "Σεπτέμβριο", "Οκτώβριο", "Νοέμβριο", "Δεκέμβριο",
]  # fmt: skip


def _month(d: date) -> Pair:
    """(English, Greek genitive): "of February" / "του Φεβρουαρίου"."""
    return MONTHS_EN[d.month - 1], MONTHS_EL[d.month - 1]


MONTHS_EL_NOM = [
    "Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος", "Ιούλιος", "Αύγουστος",
    "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος",
]  # fmt: skip


def _nom(d: date) -> str:
    """Greek nominative: "ο Φεβρουάριος"."""
    return MONTHS_EL_NOM[d.month - 1]


MONTHS_EL_NOM = [
    "Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος", "Ιούλιος", "Αύγουστος",
    "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος",
]  # fmt: skip


def _nom(d: date) -> str:
    """Greek nominative: "ο Φεβρουάριος"."""
    return MONTHS_EL_NOM[d.month - 1]


MONTHS_EL_NOM = [
    "Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος", "Ιούλιος", "Αύγουστος",
    "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος",
]  # fmt: skip


def _nom(d: date) -> str:
    """Greek nominative: "ο Φεβρουάριος"."""
    return MONTHS_EL_NOM[d.month - 1]


def _acc(d: date) -> str:
    """Greek accusative, after "τον": "τον Φεβρουάριο"."""
    return MONTHS_EL_ACC[d.month - 1]


# ---- Business -------------------------------------------------------------------------------
def _dry_run(ctx) -> int:
    """What the agents' free fixes would add to the low point, without storing anything."""
    specs = []
    for name in ACTION_AGENTS:
        try:
            specs += [s for d in AGENTS[name].propose(ctx) for s in d.adjustments]
        except Exception:  # noqa: BLE001 - a planner that can't run just adds nothing here
            continue
    return max(0, min(ctx.forecast.gap_cents, orchestrator.simulate_impact(ctx, specs)))


def _fixes(ctx, props: list[Proposal]) -> tuple[list[Candidate], bool]:
    """The agents' waiting free fixes (or the run that finds them). True if any is waiting."""
    out: list[Candidate] = []
    gap = ctx.forecast.gap_cents
    month = _month(ctx.forecast.lowest_date)
    planned = [p for p in props if p.agent in ACTION_AGENTS]
    if not planned and gap > 0:
        closable = _dry_run(ctx)
        if closable > 0:
            out.append(
                Candidate(
                    id="plan:run",
                    partner="boc",
                    kind="plan",
                    title=(
                        f"Fix {month[0]} for free",
                        f"Διορθώστε τον {_acc(ctx.forecast.lowest_date)} δωρεάν",
                    ),
                    why=(
                        f"You could be {eur(gap)} short on {day(ctx.forecast.lowest_date)}. Chasing late payments "
                        f"and moving a bill can close {eur(closable)} of it, for free. Nothing happens without your OK.",
                        f"Μπορεί να σας λείψουν {eur(gap, 'el')} στις {day(ctx.forecast.lowest_date, 'el')}. Αν "
                        f"ζητήσουμε τα χρήματα που σας χρωστούν και μετακινήσουμε έναν λογαριασμό, κλείνουν "
                        f"{eur(closable, 'el')} δωρεάν. Τίποτα δεν γίνεται χωρίς τη συγκατάθεσή σας.",
                    ),
                    cta=("Show me how", "Δείξε μου πώς"),
                    done=("Your plan is ready", "Το πλάνο σας είναι έτοιμο"),
                    benefit_cents=closable,
                    benefit_kind="gap",
                    path="/agents/run",
                )
            )
        return out, bool(out)

    waiting = False
    for p in props:
        if p.status != "proposed" or p.agent not in ACTION_AGENTS or p.kind in OFF_PLAN_KINDS:
            continue
        if p.kind == "payments.batch":
            pays = (p.payload or {}).get("payments", [])
            total = sum(x["amount_cents"] for x in pays)
            first = min((date.fromisoformat(x["execution_date"]) for x in pays), default=None)
            out.append(
                Candidate(
                    id=f"proposal:{p.id}",
                    partner="boc",
                    kind="batch",
                    title=(
                        f"Pay {len(pays)} supplier bills ({eur(total)}) in one go with Bank of Cyprus",
                        f"Πληρώστε {len(pays)} λογαριασμούς προμηθευτών ({eur(total, 'el')}) μαζί, με την Τράπεζα Κύπρου",
                    ),
                    why=(
                        f"One tap instead of {len(pays)} transfers. Each supplier is paid on time. We check the "
                        f"money is there first.",
                        f"Ένα πάτημα αντί για {len(pays)} μεταφορές. Κάθε προμηθευτής πληρώνεται στην ώρα του. "
                        f"Πρώτα ελέγχουμε ότι υπάρχουν τα χρήματα.",
                    ),
                    cta=("Pay them together", "Πληρωμή όλων μαζί"),
                    done=("Sent to Bank of Cyprus", "Στάλθηκε στην Τράπεζα Κύπρου"),
                    benefit_label=(
                        f"{len(pays)} payments in one tap",
                        f"{len(pays)} πληρωμές με ένα πάτημα",
                    ),
                    due=first,
                    path=f"/proposals/{p.id}/approve",
                    amount_cents=total,
                )
            )
            continue
        if p.impact_cents <= 0:
            continue
        waiting = True
        reminder = p.kind == "collections.reminder"
        out.append(
            Candidate(
                id=f"proposal:{p.id}",
                partner="jcc" if reminder else "boc",
                kind="free_fix",
                title=(p.title, p.title_el),
                why=(
                    (
                        "We send a friendly reminder with a card payment link, so the money comes in before "
                        "the tight weeks. You see the message before it goes.",
                        "Στέλνουμε μια ευγενική υπενθύμιση με σύνδεσμο πληρωμής με κάρτα, ώστε τα χρήματα να "
                        "έρθουν πριν από τις δύσκολες εβδομάδες. Βλέπετε το μήνυμα πριν σταλεί.",
                    )
                    if reminder
                    else (
                        "Still on time for the supplier. It keeps money in your account in the tight week.",
                        "Ο προμηθευτής πληρώνεται ακόμη εμπρόθεσμα. Έτσι μένουν χρήματα στον λογαριασμό σας "
                        "τη δύσκολη εβδομάδα.",
                    )
                ),
                cta=(
                    ("Send the reminder", "Στείλε την υπενθύμιση")
                    if reminder
                    else ("Yes, move it", "Ναι, μετακίνησέ το")
                ),
                done=("Done", "Έγινε"),
                benefit_cents=p.impact_cents,
                benefit_kind="gap",
                benefit_label=(
                    f"+{eur(p.impact_cents)} in {month[0]}, free",
                    f"+{eur(p.impact_cents, 'el')} τον {_acc(ctx.forecast.lowest_date)}, δωρεάν",
                ),
                path=f"/proposals/{p.id}/approve",
            )
        )
    return out, waiting


def _bridge(props: list[Proposal], fixes_waiting: bool) -> list[Candidate]:
    p = next((p for p in props if p.agent == "financing" and p.status == "proposed"), None)
    if p is None or fixes_waiting:
        return []  # no remaining gap, or the free fixes come first
    pl = p.payload or {}
    amount, gap = int(pl["amount_cents"]), int(pl.get("gap_cents", 0))
    payout = date.fromisoformat(pl["payout_date"])
    gap_date = date.fromisoformat(pl.get("gap_date", pl["payout_date"]))
    month = _month(gap_date)
    monthly = int(pl.get("monthly_cents", 0))
    term = int(pl.get("term_months", 12))
    return [
        Candidate(
            id=f"proposal:{p.id}",
            partner="boc",
            kind="bridge",
            title=(
                f"Borrow {eur(amount)} from Bank of Cyprus to get through {month[0]}",
                f"Δανειστείτε {eur(amount, 'el')} από την Τράπεζα Κύπρου για να περάσει ο {_nom(gap_date)}",
            ),
            why=(
                f"The free fixes cover most of the gap. This covers the last {eur(gap)}, paid in on "
                f"{day(payout)}. You pay back {eur(monthly)} a month for {term} months.",
                f"Οι δωρεάν λύσεις καλύπτουν το μεγαλύτερο μέρος. Αυτό καλύπτει τα τελευταία "
                f"{eur(gap, 'el')} και μπαίνει στις {day(payout, 'el')}. Επιστρέφετε {eur(monthly, 'el')} "
                f"τον μήνα για {term} μήνες.",
            ),
            cta=("Ask for the loan", "Αίτηση για το δάνειο"),
            done=("Loan approved", "Το δάνειο εγκρίθηκε"),
            benefit_cents=gap,
            benefit_kind="gap",
            benefit_label=(f"No {month[0]} shortfall", f"Χωρίς έλλειμμα τον {_acc(gap_date)}"),
            due=payout,
            path=f"/proposals/{p.id}/approve",
            amount_cents=amount,
        )
    ]


def _growth(plan: GrowthPlan | None, fixes_waiting: bool) -> list[Candidate]:
    if plan is None:
        return []
    s, loan = plan.summary, plan.loan
    if not (
        loan.amount_cents
        and s.coverage
        and s.coverage >= MIN_COVERAGE
        and s.net_year_cents > 0
        and s.payback_months
        and s.payback_months <= loan.term_months
    ):
        return []
    levers = [lv.id for lv in plan.levers if lv.included]
    oven = "oven" in levers
    return [
        Candidate(
            id="growth:apply",
            partner="boc",
            kind="growth_loan",
            title=(
                (
                    f"A {eur(loan.amount_cents)} loan for a new oven pays for itself in {s.payback_months} months"
                    if oven
                    else f"A {eur(loan.amount_cents)} loan to grow pays for itself in {s.payback_months} months"
                ),
                (
                    f"Ένα δάνειο {eur(loan.amount_cents, 'el')} για νέο φούρνο αποπληρώνεται σε {s.payback_months} μήνες"
                    if oven
                    else f"Ένα δάνειο {eur(loan.amount_cents, 'el')} για ανάπτυξη αποπληρώνεται σε {s.payback_months} μήνες"
                ),
            ),
            why=(
                f"You bake and sell more on your busiest days. You pay {eur(loan.monthly_cents)} a month and "
                f"still keep {eur(s.net_year_cents)} more in the first year. Bank of Cyprus decides on the loan.",
                f"Ψήνετε και πουλάτε περισσότερα τις πιο γεμάτες μέρες. Πληρώνετε {eur(loan.monthly_cents, 'el')} "
                f"τον μήνα και σας μένουν {eur(s.net_year_cents, 'el')} περισσότερα τον πρώτο χρόνο. Την "
                f"απόφαση για το δάνειο την παίρνει η Τράπεζα Κύπρου.",
            ),
            cta=("Apply for the loan", "Αίτηση για το δάνειο"),
            done=("Application sent", "Η αίτηση στάλθηκε"),
            benefit_cents=s.net_year_cents,
            benefit_kind="year",
            benefit_label=(
                f"+{eur(s.net_year_cents)} in year one",
                f"+{eur(s.net_year_cents, 'el')} τον πρώτο χρόνο",
            ),
            fit_adjust=-LOANS_AFTER_FIXES if fixes_waiting else 0.0,
            path="/financing/growth/apply",
            body={"levers": levers},
            amount_cents=loan.amount_cents,
        )
    ]


async def _funding(
    db: Session, bank: BankClient, jinius: JiniusClient, fixes_waiting: bool, ctx, plan
) -> list[Candidate]:
    """The Funding agent (app/agents/funding.py): "Keep your cash working: finance the oven and
    hire a baker", only when the engine recommends borrowing and no funding plan is running."""
    from app.agents.funding import KIND, draft_for
    from app.funding import service as funding
    from app.plans_guided import service as guided

    plan = guided.active(db, "business")
    if plan is not None and plan.kind == KIND:
        return []
    try:
        # Reuse the inputs and the growth plan this request already has (fast, same numbers).
        c = await funding.compare(db, bank, jinius, purchase="oven", inputs=ctx.inputs, plan=plan)
    except Exception:  # noqa: BLE001 - no comparison means no move, not an error
        return []
    d = draft_for(c)
    if d is None:
        return []
    hire = bool(c.loan.hire_month and c.hire and c.hire.pays_for_itself)
    return [
        Candidate(
            id="funding:oven",
            partner="boc",
            kind="funding",
            title=(
                "Keep your cash working: finance the oven and hire a baker"
                if hire
                else "Keep your cash working: finance the oven",
                "Τα μετρητά σας να δουλεύουν: δάνειο για τον φούρνο και πρόσληψη αρτοποιού"
                if hire
                else "Τα μετρητά σας να δουλεύουν: δάνειο για τον φούρνο",
            ),
            why=(c.reason, c.reason_el),
            cta=("Cash or loan?", "Μετρητά ή δάνειο;"),
            done=("Plan started", "Το πλάνο ξεκίνησε"),
            benefit_cents=c.net_vs_cash_cents,
            benefit_kind="year",
            benefit_label=(
                f"+{eur(c.net_vs_cash_cents)} by year end",
                f"+{eur(c.net_vs_cash_cents, 'el')} ως το τέλος του χρόνου",
            ),
            fit_adjust=-LOANS_AFTER_FIXES if fixes_waiting else 0.0,
            method=None,
            href="/funding",
        )
    ]


def _banking(ctx) -> list[Candidate]:
    out: list[Candidate] = []
    for d in banking.einvoice_drafts(ctx):
        pl = d.payload
        sooner = pl.get("days_sooner")
        target = date.fromisoformat(pl["einvoice_date"])
        out.append(
            Candidate(
                id=f"einvoice:{pl['invoice_id']}",
                partner="jinius",
                kind="einvoice",
                title=(
                    f"Send {pl['customer']}'s invoice through Jinius and get paid sooner",
                    f"Στείλτε το τιμολόγιο στο {pl['customer']} μέσω Jinius και πληρωθείτε νωρίτερα",
                ),
                why=(
                    f"Public bodies pay Jinius invoices within 20 days. Your {eur(pl['amount_cents'])} should "
                    f"arrive by {day(target)}" + (f", {sooner} days sooner." if sooner else "."),
                    f"Οι δημόσιοι φορείς πληρώνουν τα τιμολόγια Jinius μέσα σε 20 μέρες. Τα "
                    f"{eur(pl['amount_cents'], 'el')} θα έρθουν έως {day(target, 'el')}"
                    + (f", {sooner} μέρες νωρίτερα." if sooner else "."),
                ),
                cta=("Send it through Jinius", "Αποστολή μέσω Jinius"),
                done=("Sent through Jinius", "Στάλθηκε μέσω Jinius"),
                benefit_cents=pl["amount_cents"],
                benefit_kind="sooner",
                benefit_label=(
                    (
                        f"{eur(pl['amount_cents'])}, {sooner} days sooner",
                        f"{eur(pl['amount_cents'], 'el')}, {sooner} μέρες νωρίτερα",
                    )
                    if sooner
                    else (
                        f"{eur(pl['amount_cents'])} by {day(target)}",
                        f"{eur(pl['amount_cents'], 'el')} έως {day(target, 'el')}",
                    )
                ),
                due=target,
                path=f"/banking/einvoice/{pl['invoice_id']}",
            )
        )
    payroll = banking.payroll_drafts(ctx)
    if payroll:
        pl = payroll[0].payload
        when = date.fromisoformat(pl["execution_date"])
        people = len(pl.get("lines", []))
        month = _month(when)
        thirteenth = pl.get("kind") == "13th"
        out.append(
            Candidate(
                id=f"payroll:{pl['execution_date']}",
                partner="boc",
                kind="payroll",
                title=(
                    (
                        "Pay the 13th salary in one go with Bank of Cyprus"
                        if thirteenth
                        else f"Pay your staff for {month[0]} in one go with Bank of Cyprus"
                    ),
                    (
                        "Πληρώστε τον 13ο μισθό μαζί, με την Τράπεζα Κύπρου"
                        if thirteenth
                        else f"Πληρώστε το προσωπικό για τον {_acc(when)} μαζί, με την Τράπεζα Κύπρου"
                    ),
                ),
                why=(
                    f"{people} people, {eur(pl['total_cents'])}, paid on {day(when)}. One tap instead of "
                    f"{people} transfers. We check the money is there first.",
                    f"{people} άτομα, {eur(pl['total_cents'], 'el')}, στις {day(when, 'el')}. Ένα πάτημα αντί "
                    f"για {people} μεταφορές. Πρώτα ελέγχουμε ότι υπάρχουν τα χρήματα.",
                ),
                cta=("Pay my staff", "Πληρωμή προσωπικού"),
                done=("Salaries scheduled", "Οι μισθοί προγραμματίστηκαν"),
                benefit_label=(
                    f"{eur(pl['total_cents'])} to {people} people, one tap",
                    f"{eur(pl['total_cents'], 'el')} σε {people} άτομα, ένα πάτημα",
                ),
                due=when,
                path=f"/banking/payroll/{pl['execution_date']}",
                amount_cents=pl["total_cents"],
            )
        )
    bills = sorted(
        (b for b in banking.utility_bills(ctx) if b["status"] == "due"), key=lambda b: b["due_date"]
    )
    for b in bills[:MAX_UTILITIES]:
        due = (
            b["due_date"] if isinstance(b["due_date"], date) else date.fromisoformat(b["due_date"])
        )
        out.append(
            Candidate(
                id=f"utility:{b['bill_id']}",
                partner="boc",
                kind="utility",
                title=(
                    f"Pay the {b['label']} bill ({eur(b['amount_cents'])}) from Bank of Cyprus",
                    f"Πληρώστε τον λογαριασμό {b['label_el']} ({eur(b['amount_cents'], 'el')}) από την Τράπεζα Κύπρου",
                ),
                why=(
                    f"Paid on {day(due)}. No queue, no late fee.",
                    f"Πληρώνεται στις {day(due, 'el')}. Χωρίς ουρά, χωρίς πρόστιμο.",
                ),
                cta=("Pay it on time", "Πληρωμή στην ώρα του"),
                done=("Bill scheduled", "Ο λογαριασμός προγραμματίστηκε"),
                benefit_label=(f"On time on {day(due)}", f"Στην ώρα του, {day(due, 'el')}"),
                due=due,
                path=f"/banking/utilities/{b['bill_id']}/pay",
                amount_cents=b["amount_cents"],
            )
        )
    return out


async def _jinius(
    db: Session, jinius: JiniusClient, ctx, plan: GrowthPlan | None
) -> list[Candidate]:
    out: list[Candidate] = []
    today = ctx.inputs.today
    try:
        sup = await invites.suppliers(db, jinius)
        s = await shop.get(db, jinius)
    except JiniusUnavailable:
        return out
    for item in sup["items"]:
        if item["status"] != "proposed":
            continue
        out.append(
            Candidate(
                id=f"invite:{item['supplier_id']}",
                partner="jinius",
                kind="invite",
                title=(
                    f"Invite {item['name']} to Jinius",
                    f"Προσκαλέστε την {item['name']} στο Jinius",
                ),
                why=(
                    "Their bills will arrive on Jinius and you pay them in one tap. We wrote the invitation for you.",
                    "Οι λογαριασμοί τους θα έρχονται στο Jinius και θα τους πληρώνετε με ένα πάτημα. Την "
                    "πρόσκληση την έχουμε γράψει εμείς.",
                ),
                cta=("Send the invitation", "Αποστολή πρόσκλησης"),
                done=("Invitation sent", "Η πρόσκληση στάλθηκε"),
                benefit_label=(
                    f"{eur(item['open_cents'])} of bills, paid in one tap",
                    f"{eur(item['open_cents'], 'el')} λογαριασμοί, πληρωμή με ένα πάτημα",
                ),
                path=f"/jinius/suppliers/{item['supplier_id']}/invite",
            )
        )
    if s.get("shop") is None:
        mkt = next((lv for lv in plan.levers if lv.id == "marketplace"), None) if plan else None
        gain = mkt.gain_year_cents if mkt else 0
        products = len((s.get("draft") or {}).get("products", []))
        soon = next(
            (
                sg
                for sg in sorted(ctx.inputs.signals, key=lambda x: x.start)
                if today < sg.start <= today + timedelta(days=SIGNAL_WINDOW)
            ),
            None,
        )
        out.append(
            Candidate(
                id="shop:create",
                partner="jinius",
                kind="shop",
                title=(
                    (
                        "Open your online shop on Jinius before the Christmas market"
                        if soon and "christmas" in soon.name.lower()
                        else f"Open your online shop on Jinius before {day(soon.start)}"
                        if soon
                        else "Open your online shop on Jinius"
                    ),
                    (
                        "Ανοίξτε το online κατάστημά σας στο Jinius πριν από τη Χριστουγεννιάτικη αγορά"
                        if soon and "christmas" in soon.name.lower()
                        else f"Ανοίξτε το online κατάστημά σας στο Jinius πριν από τις {day(soon.start, 'el')}"
                        if soon
                        else "Ανοίξτε το online κατάστημά σας στο Jinius"
                    ),
                ),
                why=(
                    f"We have set it up with your {products} products. Online orders could bring you about "
                    f"{eur(gain)} a year"
                    + (f". The market starts on {day(soon.start)}." if soon else "."),
                    f"Το έχουμε ετοιμάσει με τα {products} προϊόντα σας. Οι online παραγγελίες μπορεί να σας "
                    f"φέρουν περίπου {eur(gain, 'el')} τον χρόνο"
                    + (f". Η αγορά ξεκινά στις {day(soon.start, 'el')}." if soon else "."),
                ),
                cta=("Open my shop", "Άνοιγμα καταστήματος"),
                done=("Sent to Jinius for a quick check", "Στάλθηκε στο Jinius για έλεγχο"),
                benefit_cents=gain,
                benefit_kind="year" if gain else "none",
                due=soon.start if soon else None,
                path="/jinius/shop",
            )
        )
    return out


def _tenders(db: Session, plan: GrowthPlan | None) -> list[Candidate]:
    from app.routers import offers as offers_router  # avoid an import cycle at module load

    oven = bool(plan and any(lv.id == "oven" and lv.included for lv in plan.levers))
    items = offers_router.savings_for(
        db, get_offers_provider(), "business", offers_router.read_state(db)
    )["items"]
    open_ = sorted(
        (
            i
            for i in items
            if i["status"] == "open"
            and i.get("same_quality")
            and i["saving_year_cents"] > 0
            # a new oven under warranty ends the service visits: don't tender for them
            and not (oven and i["category"] == "oven_service")
        ),
        key=lambda i: -i["saving_year_cents"],
    )
    out = []
    for i in open_[:MAX_TENDERS]:
        cand, cur = i["candidate"], i["current"]
        out.append(
            Candidate(
                id=f"tender:{i['id']}",
                partner="jinius",
                kind="tender",
                title=(
                    f"Ask for cheaper {i['label']} prices through Jinius: save {eur(i['saving_year_cents'])} a year",
                    f"Ζητήστε φθηνότερες τιμές για {i['label_el']} μέσω Jinius: κερδίζετε {eur(i['saving_year_cents'], 'el')} τον χρόνο",
                ),
                why=(
                    f"{cand['supplier']} sells the same quality for {eur(cand['unit_price_cents'])} a {cur['unit']} "
                    f"instead of {eur(cur['unit_price_cents'])}. This only asks for a price. Nothing is ordered.",
                    f"Η {cand['supplier']} πουλά την ίδια ποιότητα με {eur(cand['unit_price_cents'], 'el')} το "
                    f"{cur['unit_el']} αντί για {eur(cur['unit_price_cents'], 'el')}. Ζητάμε μόνο τιμή. Δεν "
                    f"παραγγέλνουμε τίποτα.",
                ),
                cta=("Ask for prices", "Ζήτησε τιμές"),
                done=("Request sent through Jinius", "Το αίτημα στάλθηκε μέσω Jinius"),
                benefit_cents=i["saving_year_cents"],
                benefit_kind="year",
                path=f"/offers/savings/{i['id']}/switch",
            )
        )
    return out


async def business(
    db: Session, bank: BankClient, jinius: JiniusClient
) -> tuple[date, list[Candidate]]:
    from app.routers import growth as growth_router  # the growth plan exactly as the page shows

    conn = active_connection(db)
    ctx = await orchestrator.build_context(db, bank, jinius, conn.subscription_id)
    props = orchestrator.list_proposals(db)
    fixes, waiting = _fixes(ctx, props)
    plan: GrowthPlan | None = None
    try:
        plan = await growth_router._plan_for(db, ctx.inputs, Assumptions())
    except Exception:  # noqa: BLE001 - no growth case means no growth action, not an error
        plan = None
    growth = _growth(plan, waiting) if growth_router.get_application(db) is None else []
    cands = (
        fixes
        + _bridge(props, waiting)
        + growth
        + _banking(ctx)
        + await _jinius(db, jinius, ctx, plan)
        + _tenders(db, plan)
        + _loan_offers(db, "business")
        + _inventory(db, ctx)
        # The Funding agent (app/agents/funding.py) before anything that writes, so no row lock is
        # held while it works the comparison out.
        + await _funding(db, bank, jinius, waiting, ctx, plan)
        + b2c.staff_candidates(db)
    )
    return ctx.inputs.today, cands


MAX_INVENTORY = 2


def _inventory(db: Session, ctx) -> list[Candidate]:
    """The top equipment and stock needs (GET /inventory/needs) whose main action is one tap:
    a warranty claim, a cheaper Jinius quote, or a payment the buffer can take. A loan needs the
    consent screen, so it links to the Inventory page."""
    try:
        from app.inventory import state as inv_state
        from app.routers.inventory import _build_needs

        data = _build_needs(
            db, ctx.inputs, get_offers_provider(), inv_state.read(db, ctx.inputs.today)
        )
    except Exception:  # noqa: BLE001 - a broken neighbour must not break the home page
        return []
    out: list[Candidate] = []
    for n in data["needs"]:
        if n["status"] != "open" or n["level"] == "ok" or not n["primary"]:
            continue
        opt = next((o for o in n["options"] if o["kind"] == n["primary"]), None)
        title = (n["title"], n["title_el"])
        why = (n["plain"], n["plain_el"])
        base = dict(id=f"inventory:{n['id']}", kind="inventory", title=title, why=why,
                    due=date.fromisoformat(n["date"]))  # fmt: skip
        if n["primary"] == "free_fix" and opt:
            out.append(Candidate(**base, partner="boc", path=opt["path"],
                                 cta=("Claim under warranty", "Επισκευή με την εγγύηση"),
                                 done=("Warranty claim logged", "Το αίτημα εγγύησης καταγράφηκε"),
                                 benefit_label=("Free repair", "Δωρεάν επισκευή")))  # fmt: skip
        elif n["primary"] == "jinius_tender" and opt and opt.get("path"):
            saving = int(opt.get("saving_year_cents") or 0)
            out.append(Candidate(**base, partner="jinius", path=opt["path"],
                                 cta=("Request quotes via Jinius Tenders", "Προσφορές μέσω Jinius Tenders"),
                                 done=("Quotes requested", "Ζητήθηκαν προσφορές"),
                                 benefit_cents=saving, benefit_kind="year" if saving else "none"))  # fmt: skip
        elif n["primary"] == "cash" and opt:
            out.append(Candidate(**base, partner="boc", path=opt["path"], body=opt["body"],
                                 amount_cents=n["cost_cents"],
                                 cta=("Pay from cash", "Πληρωμή με μετρητά"),
                                 done=("In your plan", "Στο πλάνο σας")))  # fmt: skip
        elif n["primary"] == "loan":
            out.append(Candidate(**base, partner="boc", method=None, href="/inventory",
                                 cta=("See the options", "Δείτε τις επιλογές"),
                                 done=("Opened", "Άνοιξε"), fit_adjust=-LOANS_AFTER_FIXES))  # fmt: skip
        if len(out) >= MAX_INVENTORY:
            break
    return out


# ---- Personal -------------------------------------------------------------------------------
def personal_actions(db: Session) -> tuple[date, list[Candidate]]:
    active_connection(db, "personal")
    today = get_settings().today("personal")
    sc = personal.scenario(today)
    row = db.get(PersonalState, 1)
    state = personal.normalise(row.data if row else None, sc.demo)
    sav = personal.savings(sc, state)
    out: list[Candidate] = []
    for s in sav["suggestions"]:
        if s["status"] != "proposed" or s["kind"] not in ("move_idle_cash", "round_up"):
            continue
        idle = s["kind"] == "move_idle_cash"
        out.append(
            Candidate(
                id=f"suggestion:{s['id']}",
                partner="boc",
                kind="idle_cash" if idle else "round_up",
                title=(
                    (
                        f"{s['action_label']} at Bank of Cyprus: it earns {eur(s['yearly_saving_cents'])} a year"
                        if idle
                        else "Save your spare change without noticing"
                    ),
                    (
                        f"{s['action_label_el']} στην Τράπεζα Κύπρου: σας αποδίδει {eur(s['yearly_saving_cents'], 'el')} τον χρόνο"
                        if idle
                        else "Μαζέψτε τα ψιλά σας χωρίς να το καταλάβετε"
                    ),
                ),
                why=(s["body"], s["body_el"]),
                cta=(
                    ("Move it to savings", "Μεταφορά στις αποταμιεύσεις")
                    if idle
                    else ("Turn it on", "Ενεργοποίηση")
                ),
                done=("Done", "Έγινε"),
                benefit_cents=s["yearly_saving_cents"],
                benefit_kind="year",
                path=f"/personal/suggestions/{s['id']}/approve",
            )
        )
    for g in sav["goals"]:
        if g.get("big"):
            continue  # home and car goals: app/actions/b2c.py
        if g.get("standing_order") or g["saved_cents"] >= g["target_cents"]:
            continue
        monthly = min(1_000_000, max(1_000, int(g["monthly_needed_cents"])))
        target = date.fromisoformat(str(g["target_date"]))
        out.append(
            Candidate(
                id=f"standing_order:{g['id']}",
                partner="boc",
                kind="standing_order",
                title=(
                    f"Put {eur(monthly)} a month towards {g['name']}, automatically",
                    f"Βάζετε {eur(monthly, 'el')} τον μήνα για «{g['name']}», αυτόματα",
                ),
                why=(
                    f"Bank of Cyprus moves it to savings every month with a standing order. {g['name']} is ready "
                    f"by {day(target)}.",
                    f"Η Τράπεζα Κύπρου το μεταφέρει στις αποταμιεύσεις κάθε μήνα με πάγια εντολή. Ο στόχος "
                    f"«{g['name']}» θα είναι έτοιμος έως {day(target, 'el')}.",
                ),
                cta=("Set it up", "Ρύθμιση"),
                done=("Standing order set up", "Η πάγια εντολή δημιουργήθηκε"),
                benefit_kind="monthly",
                benefit_label=(
                    f"{g['name']} on track for {day(target)}",
                    f"«{g['name']}» εντός στόχου για {day(target, 'el')}",
                ),
                path=f"/personal/goals/{g['id']}/standing-order",
                body={"amount_cents": monthly, "frequency": "MONTHLY"},
                amount_cents=monthly,
            )
        )
    due_bills = sorted(
        (b for b in personal.household_bills(sc, state) if b["status"] == "due"),
        key=lambda b: str(b["due_date"]),
    )
    for b in due_bills[:MAX_UTILITIES]:
        due = date.fromisoformat(str(b["due_date"]))
        out.append(
            Candidate(
                id=f"bill:{b['bill_id']}",
                partner="boc",
                kind="bill",
                title=(
                    f"Pay {b['label']} ({eur(b['amount_cents'])}) from Bank of Cyprus",
                    f"Πληρώστε {b['label_el']} ({eur(b['amount_cents'], 'el')}) από την Τράπεζα Κύπρου",
                ),
                why=(
                    f"Paid on {day(due)}. No queue, no late fee.",
                    f"Πληρώνεται στις {day(due, 'el')}. Χωρίς ουρά, χωρίς πρόστιμο.",
                ),
                cta=("Pay it on time", "Πληρωμή στην ώρα του"),
                done=("Bill scheduled", "Ο λογαριασμός προγραμματίστηκε"),
                benefit_label=(f"On time on {day(due)}", f"Στην ώρα του, {day(due, 'el')}"),
                due=due,
                path=f"/personal/bills/{b['bill_id']}/pay",
                amount_cents=b["amount_cents"],
            )
        )
    ef = sav.get("emergency_fund") or {}
    if ef.get("months_covered", 0) >= 3:
        out.append(
            Candidate(
                id="invest:plan",
                partner="boc",
                kind="invest",
                title=(
                    "Your safety net is in place: let spare money grow",
                    "Το αποθεματικό σας είναι έτοιμο: αφήστε τα επιπλέον να μεγαλώσουν",
                ),
                why=(
                    f"You have {ef['months_covered']:g} months of spending saved. Extra money could grow in a "
                    f"Bank of Cyprus fund. This is information, not advice.",
                    f"Έχετε στην άκρη {str(ef['months_covered']).replace('.', ',')} μήνες εξόδων. Τα επιπλέον "
                    f"μπορούν να μεγαλώσουν σε ένα αμοιβαίο της Τράπεζας Κύπρου. Είναι ενημέρωση, όχι συμβουλή.",
                ),
                cta=("See the options", "Δείτε τις επιλογές"),
                done=("Opened", "Άνοιξε"),
                method=None,
                href="/personal/invest",
            )
        )
    return today, out + _loan_offers(db, "personal") + b2c.big_goal_candidates(db)


def _loan_offers(db: Session, workspace: str) -> list[Candidate]:
    """A Bank of Cyprus answer to a smart-loan application, waiting to be accepted (app/loans)."""
    from app.loans import service as loans

    out = []
    for item in loans.store.list_items(db, loans.PARTNER, loans.KIND, status="decided",
                                       workspace=workspace):  # fmt: skip
        d = item.decision or {}
        if d.get("decision") not in ("preapproved", "conditional"):
            continue
        purpose = item.data["purpose"]
        out.append(Candidate(
            id=f"loan:{item.id}", partner="boc", kind="growth_loan",
            title=(f"Bank of Cyprus said yes: {eur(d['amount_cents'])} for {purpose}",
                   f"Η Τράπεζα Κύπρου είπε ναι: {eur(d['amount_cents'], 'el')} για {purpose}"),
            why=(f"{eur(d['monthly_cents'])} a month for {d['term_months']} months. Valid until "
                 f"{day(date.fromisoformat(d['expires_at']))}.",
                 f"{eur(d['monthly_cents'], 'el')} τον μήνα για {d['term_months']} μήνες. Ισχύει "
                 f"έως {day(date.fromisoformat(d['expires_at']), 'el')}."),
            cta=("Accept the offer", "Αποδοχή της προσφοράς"),
            done=("Accepted: it's in your plan", "Αποδεκτή: είναι στο πλάνο σας"),
            due=date.fromisoformat(d["expires_at"]),
            path=f"/loans/applications/{item.id}/accept",
            amount_cents=d["amount_cents"],
        ))  # fmt: skip
    return out


# ---- Entry point ----------------------------------------------------------------------------
async def next_actions(
    db: Session,
    bank: BankClient,
    jinius: JiniusClient,
    workspace: Literal["business", "personal"],
    lang: Literal["en", "el"],
    limit: int = 10,
) -> NextActionsOut:
    if workspace == "personal":
        today, cands = personal_actions(db)
    else:
        today, cands = await business(db, bank, jinius)
    ranked = localise(cands, today, lang)
    return NextActionsOut(
        workspace=workspace, lang=lang, today=today, actions=ranked[:limit], total=len(ranked)
    )
