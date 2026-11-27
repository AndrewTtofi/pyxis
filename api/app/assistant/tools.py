"""The assistant's tools: read live data, return facts + cards + actions. Shared by both engines.

Rules:
- Tools only read. They reuse the routers' own functions (forecast, ledger, afford, financing,
  brief) and the personal engine, so the assistant always agrees with the pages.
- An action is either navigation (`href`) or a call to an existing endpoint that the user must
  tap (approve a proposal, approve a savings suggestion, create a goal, add a what-if, run the
  agents). Those endpoints write their own audit entries.
- `data` holds the facts the reply is built from (raw cents and ISO dates) and is what the
  Claude engine sees as the tool result.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app import brief as brief_mod
from app.agents import orchestrator
from app.agents.text import day, eur
from app.forecast import service
from app.forecast.engine import HORIZON_DAYS, Forecast
from app.integrations.bank.base import BankClient
from app.integrations.factory import get_offers_provider
from app.integrations.jinius.base import JiniusClient
from app.models import PersonalState, Proposal
from app.offers import engine as offers_engine
from app.personal import engine as personal
from app.personal.scenario import CATEGORIES
from app.routers import afford as afford_router
from app.routers import financing as financing_router
from app.routers import ledger as ledger_router
from app.routers import offers as offers_router
from app.routers.bank import active_connection
from app.routers.forecast import cash_buffer_cents
from app.routers.personal import STATE_ID

MAX_POINTS = 100
MAX_LIST = 6


# ---- Plumbing ---------------------------------------------------------------------------
def L(lang: str, en: str, el: str) -> str:
    return el if lang == "el" else en


@dataclass
class ToolResult:
    data: dict[str, Any]
    cards: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)


class Ctx:
    """One chat turn: the request's DB session and clients, plus per-turn caches."""

    def __init__(
        self,
        db: Session,
        bank: BankClient,
        jinius: JiniusClient,
        lang: str,
        workspace: str,
        today: date,
        account_type: str = "both",
    ) -> None:
        self.db, self.bank, self.jinius = db, bank, jinius
        self.lang, self.workspace, self.today = lang, workspace, today
        self.account_type = account_type  # "business" | "personal" | "both"
        # 409 without a bank connection (an imported statement counts), like other routers
        self.conn = active_connection(db, "personal" if workspace == "personal" else "business")
        self._inputs: service.Inputs | None = None
        self._forecast: Forecast | None = None
        self._personal: tuple[Any, dict] | None = None

    def t(self, en: str, el: str) -> str:
        return L(self.lang, en, el)

    def eur(self, cents: int) -> str:
        return eur(cents, self.lang)

    def day(self, d: date | str) -> str:
        return day(d if isinstance(d, date) else date.fromisoformat(d), self.lang)

    async def inputs(self) -> service.Inputs:
        if self._inputs is None:
            self._inputs = await service.gather(self.conn.subscription_id, self.bank, self.jinius)
        return self._inputs

    async def forecast(self) -> Forecast:
        if self._forecast is None:
            inputs = await self.inputs()
            self._forecast = service.run(inputs, service.adjustments_from_db(self.db, inputs))
        return self._forecast

    def personal(self) -> tuple[Any, dict]:
        """(scenario, state) without creating the state row: the assistant never writes."""
        if self._personal is None:
            row = self.db.get(PersonalState, STATE_ID)
            sc = personal.scenario(self.today)
            state = personal.normalise(row.data if row else None, sc.demo)
            self._personal = (sc, state)
        return self._personal

    def open_proposals(self) -> list[Proposal]:
        return [p for p in orchestrator.list_proposals(self.db) if p.status == "proposed"]


def metric(label: str, cents: int, d: date | str | None = None, tone: str | None = None) -> dict:
    iso = d.isoformat() if isinstance(d, date) else d
    return {"type": "metric", "label": label, "value_cents": cents, "date": iso, "tone": tone}


def list_card(title: str, items: list[dict]) -> dict:
    return {"type": "list", "title": title, "items": items}


def item(label: str, detail: str | None = None, amount_cents: int | None = None) -> dict:
    return {"label": label, "detail": detail, "amount_cents": amount_cents}


def forecast_card(points: list[dict], with_key: str | None = None) -> dict:
    step = max(1, -(-len(points) // MAX_POINTS))
    out = []
    for p in points[::step]:
        out.append(
            {
                "date": str(p["date"]),
                "balance_cents": p["balance_cents"],
                "with_change_cents": p[with_key] if with_key else p["balance_cents"],
            }
        )
    return {"type": "forecast", "points": out}


def nav(label: str, href: str) -> dict:
    return {"label": label, "href": href}


def call(
    label: str, path: str, done: str, body: Any = None, method: str = "POST", confirm: bool = True
) -> dict:
    return {
        "label": label,
        "method": method,
        "path": path,
        "body": body,
        "done_label": done,
        "confirm": confirm,
    }


def approve_proposal(ctx: Ctx, p: Proposal) -> dict:
    return call(
        ctx.t(f"Approve: {p.title}", f"Έγκριση: {p.title_el}"),
        f"/proposals/{p.id}/approve",
        ctx.t("Approved", "Εγκρίθηκε"),
    )


def proposal_data(p: Proposal) -> dict:
    return {
        "id": p.id,
        "agent": p.agent,
        "kind": p.kind,
        "title": p.title,
        "title_el": p.title_el,
        "impact_cents": p.impact_cents,
    }


def tone_for(cents: int, floor: int = 0) -> str:
    return "bad" if cents < 0 else ("warn" if cents < floor else "good")


# ---- Business ---------------------------------------------------------------------------
async def forecast_summary(ctx: Ctx, focus: str = "overview") -> ToolResult:
    """Cash today, lowest point and when, the gap, VAT and how many decisions wait."""
    f = await ctx.forecast()
    buffer = cash_buffer_cents(ctx.db)
    pending = ctx.open_proposals()
    data = {
        "today": ctx.today.isoformat(),
        "cash_today_cents": f.opening_balance_cents,
        "lowest_cents": f.lowest_balance_cents,
        "lowest_date": f.lowest_date.isoformat(),
        "first_negative_date": f.first_negative_date.isoformat() if f.first_negative_date else None,
        "gap_cents": f.gap_cents,
        "at_risk_cents": f.at_risk_cents,
        "closing_cents": f.points[-1]["balance_cents"],
        "horizon_end": (ctx.today + timedelta(days=HORIZON_DAYS - 1)).isoformat(),
        "buffer_cents": buffer,
        "vat": f.vat,
        "open_proposals": len(pending),
        "helpful_proposals": sum(1 for p in pending if p.impact_cents > 0),
    }
    cash = metric(ctx.t("In the bank today", "Στην τράπεζα σήμερα"), f.opening_balance_cents)
    low = metric(
        ctx.t("Lowest point", "Χαμηλότερο σημείο"),
        f.lowest_balance_cents,
        f.lowest_date,
        tone_for(f.lowest_balance_cents, buffer),
    )
    if focus == "cash":
        cards = [cash]
    elif focus == "lowest":
        cards = [low, forecast_card(f.points)]
    else:
        cards = [cash, low, forecast_card(f.points)]
    actions = [nav(ctx.t("Open cash flow", "Άνοιγμα ταμειακών ροών"), "/cashflow")]
    if f.gap_cents and pending:
        actions.insert(0, nav(ctx.t("Review the plan", "Δείτε το πλάνο"), "/agents"))
    return ToolResult(data, cards, actions)


async def receivables(ctx: Ctx) -> ToolResult:
    """Overdue customer invoices (who owes the business), with reminder approvals."""
    led = await ledger_router.get_ledger(ctx.db, ctx.jinius)
    rec = led.receivables
    overdue = sorted((i for i in rec.items if i.days_overdue > 0), key=lambda i: -i.amount_cents)
    open_ = [i for i in rec.items if i.days_overdue <= 0]
    pending = {p.id: p for p in ctx.open_proposals()}
    data = {
        "overdue_total_cents": rec.overdue_cents,
        "open_total_cents": rec.total_cents,
        "not_due_cents": sum(i.amount_cents for i in open_),
        "overdue": [
            {
                "customer": i.customer_name,
                "number": i.number,
                "amount_cents": i.amount_cents,
                "days_overdue": i.days_overdue,
                "due_date": i.due_date.isoformat(),
                "reminder_proposal_id": i.pending_proposal.id if i.pending_proposal else None,
                "reminder_sent_on": i.reminder_sent_on.isoformat() if i.reminder_sent_on else None,
            }
            for i in overdue
        ],
        "next_due": [
            {
                "customer": i.customer_name,
                "amount_cents": i.amount_cents,
                "due": i.due_date.isoformat(),
            }
            for i in sorted(open_, key=lambda i: i.due_date)[:3]
        ],
    }
    cards: list[dict] = []
    if overdue:
        cards.append(
            list_card(
                ctx.t("Overdue invoices", "Ληξιπρόθεσμα τιμολόγια"),
                [
                    item(
                        i.customer_name,
                        ctx.t(f"{i.days_overdue} days late", f"καθυστερεί {i.days_overdue} μέρες"),
                        i.amount_cents,
                    )
                    for i in overdue[:MAX_LIST]
                ],
            )
        )
    elif open_:
        cards.append(
            list_card(
                ctx.t("Invoices coming in", "Τιμολόγια που έρχονται"),
                [
                    item(
                        i.customer_name,
                        ctx.t(f"due {ctx.day(i.due_date)}", f"λήγει {ctx.day(i.due_date)}"),
                        i.amount_cents,
                    )
                    for i in sorted(open_, key=lambda i: i.due_date)[:MAX_LIST]
                ],
            )
        )
    actions = []
    for i in overdue:
        ref = i.pending_proposal
        if ref and ref.id in pending:
            actions.append(
                call(
                    ctx.t(
                        f"Approve: chase {i.customer_name}",
                        f"Έγκριση: υπενθύμιση στο {i.customer_name}",
                    ),
                    f"/proposals/{ref.id}/approve",
                    ctx.t("Reminder approved", "Η υπενθύμιση εγκρίθηκε"),
                )
            )
    if overdue and not actions and not any(i.reminder_sent_on for i in overdue):
        actions.append(
            call(
                ctx.t("Ask the agents for reminders", "Ζητήστε υπενθυμίσεις από τους πράκτορες"),
                "/agents/run",
                ctx.t("Done", "Έγινε"),
                confirm=False,
            )
        )
    actions.append(nav(ctx.t("See invoices", "Δείτε τα τιμολόγια"), "/invoices"))
    return ToolResult(data, cards, actions)


async def bills_due(ctx: Ctx, days: int = 14) -> ToolResult:
    """Supplier bills leaving in the next `days` days (and the next big one after that)."""
    led = await ledger_router.get_ledger(ctx.db, ctx.jinius)
    pay = led.payables
    until = ctx.today + timedelta(days=days)
    soon = sorted((b for b in pay.items if b.pay_date <= until), key=lambda b: b.pay_date)
    later = sorted((b for b in pay.items if b.pay_date > until), key=lambda b: -b.amount_cents)
    data = {
        "days": days,
        "due_soon_total_cents": sum(b.amount_cents for b in soon),
        "open_total_cents": pay.total_cents,
        "due_soon": [
            {
                "supplier": b.supplier_name,
                "description": b.description,
                "amount_cents": b.amount_cents,
                "pay_date": b.pay_date.isoformat(),
                "state": b.state,
            }
            for b in soon
        ],
        "biggest_later": (
            {
                "supplier": later[0].supplier_name,
                "amount_cents": later[0].amount_cents,
                "pay_date": later[0].pay_date.isoformat(),
            }
            if later
            else None
        ),
    }
    cards = []
    if soon:
        cards.append(
            list_card(
                ctx.t(f"Bills in the next {days} days", f"Λογαριασμοί τις επόμενες {days} μέρες"),
                [
                    item(b.supplier_name, ctx.day(b.pay_date), b.amount_cents)
                    for b in soon[:MAX_LIST]
                ],
            )
        )
    actions = [
        approve_proposal(ctx, p) for p in ctx.open_proposals() if p.kind.startswith("payments.")
    ]
    actions.append(nav(ctx.t("See bills", "Δείτε τους λογαριασμούς"), "/invoices"))
    return ToolResult(data, cards, actions)


async def vat(ctx: Ctx) -> ToolResult:
    """The next VAT return: period, due date, estimated amount, and the reserve proposal."""
    f = await ctx.forecast()
    v = f.vat
    reserve = [p for p in ctx.open_proposals() if p.kind.startswith("compliance.")]
    data = {"vat": v, "reserve_proposal_ids": [p.id for p in reserve]}
    cards = []
    if v:
        cards.append(
            metric(
                ctx.t(f"VAT {v['period']}", f"ΦΠΑ {v['period']}"),
                -int(v["amount_cents"]),
                v["due"],
                "warn",
            )
        )
    actions = [approve_proposal(ctx, p) for p in reserve]
    actions.append(nav(ctx.t("Open reports", "Άνοιγμα αναφορών"), "/reports"))
    return ToolResult(data, cards, actions)


async def plan(ctx: Ctx) -> ToolResult:
    """How to close the gap: open agent proposals (with approve buttons) and what's left after."""
    f = await ctx.forecast()
    pending = sorted(ctx.open_proposals(), key=lambda p: (-p.impact_cents, p.id))
    fin = await financing_router.get_financing(ctx.db, ctx.bank, ctx.jinius)
    s = fin.situation
    loan = next((o for o in fin.options if o.id == "loan"), None)
    data = {
        "gap_cents": f.gap_cents,
        "lowest_cents": f.lowest_balance_cents,
        "lowest_date": f.lowest_date.isoformat(),
        "first_negative_date": f.first_negative_date.isoformat() if f.first_negative_date else None,
        "baseline_gap_cents": s.baseline_gap_cents,
        "closed_by_plan_cents": s.closed_by_plan_cents,
        "gap_if_pending_approved_cents": s.gap_if_pending_approved_cents,
        "proposals": [proposal_data(p) for p in pending],
        "financing_offer": (
            {
                "proposal_id": fin.offer.proposal_id,
                "status": fin.offer.status,
                "amount_cents": fin.offer.amount_cents,
                "apr": fin.offer.apr,
                "term_months": fin.offer.term_months,
                "monthly_cents": fin.offer.monthly_cents,
            }
            if fin.offer
            else None
        ),
        "loan_option": (
            {
                "amount_cents": loan.amount_cents,
                "apr": loan.apr,
                "monthly_cents": loan.monthly_cents,
            }
            if loan and f.gap_cents
            else None
        ),
    }
    cards = []
    if f.gap_cents:
        cards.append(
            metric(ctx.t("Gap to close", "Κενό προς κάλυψη"), -f.gap_cents, f.lowest_date, "bad")
        )
    if pending:
        cards.append(
            list_card(
                ctx.t("Waiting for your approval", "Περιμένουν την έγκρισή σας"),
                [
                    item(
                        ctx.t(p.title, p.title_el),
                        ctx.t("raises your lowest point", "ανεβάζει το χαμηλότερο σημείο")
                        if p.impact_cents > 0
                        else None,
                        p.impact_cents or None,
                    )
                    for p in pending[:MAX_LIST]
                ],
            )
        )
    actions = [approve_proposal(ctx, p) for p in pending[:MAX_LIST]]
    if not pending and f.gap_cents:
        actions.append(
            call(
                ctx.t("Run the agents", "Εκτέλεση πρακτόρων"),
                "/agents/run",
                ctx.t("Done: new proposals are ready", "Έγινε: έτοιμες νέες προτάσεις"),
                confirm=False,
            )
        )
    actions.append(nav(ctx.t("Open the plan", "Άνοιγμα του πλάνου"), "/agents"))
    return ToolResult(data, cards, actions)


async def run_agents(ctx: Ctx) -> ToolResult:
    """Offers the "run the agents" button (the assistant doesn't run them itself)."""
    pending = ctx.open_proposals()
    data = {"open_proposals": len(pending)}
    actions = [
        call(
            ctx.t("Run the agents", "Εκτέλεση πρακτόρων"),
            "/agents/run",
            ctx.t("Done: the plan is up to date", "Έγινε: το πλάνο ενημερώθηκε"),
            confirm=False,
        ),
        nav(ctx.t("Open the plan", "Άνοιγμα του πλάνου"), "/agents"),
    ]
    return ToolResult(data, [], actions)


def _alt_label(ctx: Ctx, a: afford_router.Alternative) -> str:
    if a.kind == "split":
        return ctx.t(
            f"{a.instalments} × {eur(a.instalment_cents)} from {day(a.start_date)}",
            f"{a.instalments} × {eur(a.instalment_cents, 'el')} από {day(a.start_date, 'el')}",
        )
    if a.kind == "later":
        return ctx.t(f"Buy on {day(a.start_date)}", f"Αγορά στις {day(a.start_date, 'el')}")
    if a.kind == "smaller":
        return ctx.t(f"Spend up to {eur(a.amount_cents)}", f"Έως {eur(a.amount_cents, 'el')}")
    return ctx.t(
        f"Line up {eur(a.amount_cents)} of financing by {day(a.start_date)}",
        f"Χρηματοδότηση {eur(a.amount_cents, 'el')} έως {day(a.start_date, 'el')}",
    )


async def afford(
    ctx: Ctx, label: str, amount_cents: int, start_date: date | None = None, instalments: int = 1
) -> ToolResult:
    """Can the business afford a purchase? Runs the same check as the "Can I afford it?" page."""
    start = max(ctx.today, start_date or ctx.today)
    end = ctx.today + timedelta(days=HORIZON_DAYS - 1)
    if start > end:
        return ToolResult(
            {
                "error": "beyond_horizon",
                "start_date": start.isoformat(),
                "horizon_end": end.isoformat(),
            },
            [],
            [nav(ctx.t("Open Can I afford it?", "Άνοιγμα «Μπορώ να το αντέξω;»"), "/afford")],
        )
    body = afford_router.AffordIn(
        label=label[:120], amount_cents=amount_cents, start_date=start, instalments=instalments
    )
    out = await afford_router.check(body, ctx.db, ctx.bank, ctx.jinius)
    data = {
        "label": out.label,
        "amount_cents": out.amount_cents,
        "start_date": start.isoformat(),
        "instalments": out.instalments,
        "instalment_cents": out.payments[-1].amount_cents,
        "verdict": out.verdict,
        "worst_cents": out.worst.cents,
        "worst_date": out.worst.date.isoformat(),
        "already_short": out.already_short,
        "current_lowest_cents": out.current_lowest.cents,
        "current_lowest_date": out.current_lowest.date.isoformat(),
        "floor_cents": out.floor_cents,
        "headline": ctx.t(out.headline_en, out.headline_el),
        "detail": ctx.t(out.detail_en, out.detail_el),
        "alternatives": [
            {
                "kind": a.kind,
                "verdict": a.verdict,
                "start_date": a.start_date.isoformat(),
                "instalments": a.instalments,
                "amount_cents": a.amount_cents,
                "instalment_cents": a.instalment_cents,
            }
            for a in out.alternatives
        ],
        "earliest_comfortable_date": (
            out.earliest_comfortable_date.isoformat() if out.earliest_comfortable_date else None
        ),
        "max_comfortable_cents": out.max_comfortable_cents,
    }
    cards = [
        {
            "type": "afford",
            "verdict": out.verdict,
            "label": out.label,
            "amount_cents": out.amount_cents,
            "lowest_cents": out.worst.cents,
            "alternatives": [
                {"kind": a.kind, "label": _alt_label(ctx, a), "verdict": a.verdict}
                for a in out.alternatives
            ],
        },
        {
            "type": "forecast",
            "points": [
                {
                    "date": p.date.isoformat(),
                    "balance_cents": p.current_cents,
                    "with_change_cents": p.with_cents,
                }
                for p in out.points[:: max(1, -(-len(out.points) // MAX_POINTS))]
            ],
        },
    ]
    actions = []
    if out.instalments == 1 and out.verdict != "no":
        actions.append(
            call(
                ctx.t("Add to my cash flow", "Προσθήκη στις ταμειακές ροές"),
                "/cashflow/what-ifs",
                ctx.t("Added to your cash flow", "Προστέθηκε στις ταμειακές ροές"),
                body={
                    "kind": "one_off",
                    "on_date": start.isoformat(),
                    "amount_cents": -amount_cents,
                    "label": out.label,
                },
            )
        )
    # What is still open decides the honest next step: the plan first, then the bank's offer.
    open_props = ctx.open_proposals()
    plan_left = [p for p in open_props if p.agent != "financing" and p.impact_cents > 0]
    offer = next((p for p in open_props if p.agent == "financing"), None)
    data["plan_open"] = len(plan_left)
    data["plan_open_cents"] = sum(p.impact_cents for p in plan_left)
    data["offer_open"] = offer is not None
    if out.already_short and plan_left:
        actions.append(nav(ctx.t("Open the plan", "Άνοιγμα του πλάνου"), "/agents"))
    elif out.already_short and offer is not None:
        actions.append(
            call(
                ctx.t(f"Approve: {offer.title}", f"Έγκριση: {offer.title}"),
                f"/proposals/{offer.id}/approve",
                ctx.t("Approved", "Εγκρίθηκε"),
            )
        )
    if any(a.kind == "financing" for a in out.alternatives) or out.already_short:
        actions.append(nav(ctx.t("See financing", "Δείτε τη χρηματοδότηση"), "/financing"))
    if out.verdict != "yes":
        actions.append(loan_options_nav(ctx, out.label, amount_cents))
    actions.append(nav(ctx.t("Open Can I afford it?", "Άνοιγμα «Μπορώ να το αντέξω;»"), "/afford"))
    return ToolResult(data, cards, actions)


async def what_if(
    ctx: Ctx, label: str, amount_cents: int, on_date: date | None = None
) -> ToolResult:
    """Preview a one-off (positive = money in, negative = out) on the forecast, without saving."""
    on = max(ctx.today, on_date or ctx.today)
    end = ctx.today + timedelta(days=HORIZON_DAYS - 1)
    if on > end:
        return ToolResult(
            {"error": "beyond_horizon", "on_date": on.isoformat(), "horizon_end": end.isoformat()},
            [],
            [nav(ctx.t("Open cash flow", "Άνοιγμα ταμειακών ροών"), "/cashflow")],
        )
    inputs = await ctx.inputs()
    base = service.adjustments_from_db(ctx.db, inputs)
    current = await ctx.forecast()
    adj = service.copy_adjustments(base)
    adj.extra.append((on, amount_cents, label, "one_off"))
    after = service.run(inputs, adj)
    data = {
        "label": label,
        "amount_cents": amount_cents,
        "on_date": on.isoformat(),
        "lowest_before_cents": current.lowest_balance_cents,
        "lowest_before_date": current.lowest_date.isoformat(),
        "lowest_after_cents": after.lowest_balance_cents,
        "lowest_after_date": after.lowest_date.isoformat(),
        "gap_before_cents": current.gap_cents,
        "gap_after_cents": after.gap_cents,
        "first_negative_after": (
            after.first_negative_date.isoformat() if after.first_negative_date else None
        ),
    }
    points = [
        {"date": a["date"], "balance_cents": a["balance_cents"], "with": b["balance_cents"]}
        for a, b in zip(current.points, after.points, strict=True)
    ]
    cards = [
        metric(
            ctx.t("Lowest point with this", "Χαμηλότερο σημείο με αυτό"),
            after.lowest_balance_cents,
            after.lowest_date,
            tone_for(after.lowest_balance_cents),
        ),
        forecast_card(points, "with"),
    ]
    actions = [
        call(
            ctx.t("Add this what-if", "Προσθήκη σεναρίου"),
            "/cashflow/what-ifs",
            ctx.t("What-if added", "Το σενάριο προστέθηκε"),
            body={
                "kind": "one_off",
                "on_date": on.isoformat(),
                "amount_cents": amount_cents,
                "label": label,
            },
        ),
        nav(ctx.t("Open cash flow", "Άνοιγμα ταμειακών ροών"), "/cashflow"),
    ]
    return ToolResult(data, cards, actions)


async def financing(ctx: Ctx) -> ToolResult:
    """The financing offer (if the agents made one) and the options compared side by side."""
    fin = await financing_router.get_financing(ctx.db, ctx.bank, ctx.jinius)
    s = fin.situation
    o = fin.offer
    data = {
        "gap_cents": s.gap_cents,
        "lowest_date": s.lowest_date.isoformat(),
        "pending_actions": s.pending_actions,
        "gap_if_pending_approved_cents": s.gap_if_pending_approved_cents,
        "offer": (
            {
                "proposal_id": o.proposal_id,
                "status": o.status,
                "product": o.product,
                "amount_cents": o.amount_cents,
                "apr": o.apr,
                "term_months": o.term_months,
                "monthly_cents": o.monthly_cents,
                "total_interest_cents": o.total_interest_cents,
                "payout_date": o.payout_date.isoformat(),
                "lowest_with_cents": o.lowest_with_cents,
            }
            if o
            else None
        ),
        "options": [
            {
                "id": opt.id,
                "amount_cents": opt.amount_cents,
                "cost_cents": opt.cost_cents,
                "apr": opt.apr,
                "covers_gap": opt.covers_gap,
                "monthly_cents": opt.monthly_cents,
                "months": opt.months,
            }
            for opt in fin.options
        ],
        "indicative_limit_cents": fin.lender.indicative_limit_cents,
    }
    names = {
        "loan": ctx.t("Working-capital loan", "Δάνειο κεφαλαίου κίνησης"),
        "overdraft": ctx.t("Overdraft", "Υπερανάληψη"),
        "invoice": ctx.t("Invoice finance", "Χρηματοδότηση τιμολογίων"),
    }
    cards = []
    if s.gap_cents and fin.options:
        cards.append(
            list_card(
                ctx.t("Ways to cover the gap", "Τρόποι να καλυφθεί το κενό"),
                [
                    item(
                        names.get(opt.id, opt.id),
                        ctx.t(
                            f"costs about {eur(opt.cost_cents)}",
                            f"κοστίζει περίπου {eur(opt.cost_cents, 'el')}",
                        ),
                        opt.amount_cents,
                    )
                    for opt in fin.options
                ],
            )
        )
    actions = []
    if o and o.status == "proposed":
        actions.append(
            call(
                ctx.t(
                    f"Approve: apply for {eur(o.amount_cents)}",
                    f"Έγκριση: αίτηση για {eur(o.amount_cents, 'el')}",
                ),
                f"/proposals/{o.proposal_id}/approve",
                ctx.t("Application sent", "Η αίτηση στάλθηκε"),
            )
        )
    actions.append(nav(ctx.t("Open financing", "Άνοιγμα χρηματοδότησης"), "/financing"))
    return ToolResult(data, cards, actions)


async def weekly_brief(ctx: Ctx) -> ToolResult:
    """The next weekly brief, as the owner would get it on Monday."""
    inputs = await ctx.inputs()
    b = brief_mod.compose(ctx.db, inputs, None, ctx.lang)  # type: ignore[arg-type]
    decisions = next((s for s in b.sections if s.id == "decisions"), None)
    week = next((s for s in b.sections if s.id == "week"), None)
    data = {
        "subject": b.subject,
        "summary": b.preheader,
        "week": b.week.range,
        "decisions": [i.text for i in decisions.items] if decisions else [],
        "week_note": week.note if week else None,
    }
    cards = []
    if decisions and decisions.items:
        cards.append(
            list_card(
                decisions.title,
                [item(i.text, i.detail, i.amount_cents) for i in decisions.items[:MAX_LIST]],
            )
        )
    elif week and week.items:
        cards.append(
            list_card(
                week.title, [item(i.text, i.when, i.amount_cents) for i in week.items[:MAX_LIST]]
            )
        )
    actions = [nav(ctx.t("Open the weekly brief", "Άνοιγμα της εβδομαδιαίας ενημέρωσης"), "/brief")]
    return ToolResult(data, cards, actions)


# ---- Personal ---------------------------------------------------------------------------
def _cat_label(ctx: Ctx, key: str) -> str:
    en, el = CATEGORIES.get(key, (key, key))
    return ctx.t(en, el)


def personal_overview(ctx: Ctx) -> ToolResult:
    """Net worth, account balances and this month's income and spending."""
    sc, state = ctx.personal()
    ov = personal.overview(sc, state)
    m = ov["month"]
    data = {
        "net_worth_cents": ov["net_worth_cents"],
        "accounts": [
            {
                "id": a["id"],
                "kind": a["kind"],
                "name": ctx.t(a["name"], a["name_el"]),
                "balance_cents": a["balance_cents"],
            }
            for a in ov["accounts"]
        ],
        "month": m,
        "next_payment": ov["upcoming"][0] if ov["upcoming"] else None,
    }
    cards = [
        metric(ctx.t("Net worth", "Καθαρή θέση"), ov["net_worth_cents"]),
        list_card(
            ctx.t("Your accounts", "Οι λογαριασμοί σας"),
            [
                item(ctx.t(a["name"], a["name_el"]), a["iban_masked"], a["balance_cents"])
                for a in ov["accounts"]
            ],
        ),
    ]
    actions = [nav(ctx.t("Open personal overview", "Άνοιγμα προσωπικής επισκόπησης"), "/personal")]
    return ToolResult(data, cards, actions)


def loan_options_nav(ctx: Ctx, label: str, amount_cents: int) -> dict:
    """Smart loans (app/loans): the Bank of Cyprus options and pre-approval for this purchase."""
    from app.assistant.loan_answers import quote_href

    return nav(ctx.t("See loan options", "Δείτε επιλογές δανείου"),
               quote_href(ctx, label, amount_cents))  # fmt: skip


def personal_spending(ctx: Ctx, category: str | None = None) -> ToolResult:
    """This month's spending: the total and top categories, or one category vs last month."""
    sc, state = ctx.personal()
    ov = personal.overview(sc, state)
    cats = ov["categories"]
    m = ov["month"]
    if category:
        c = next((c for c in cats if c["key"] == category), None)
        spent = c["spent_cents"] if c else 0
        last = c["last_month_cents"] if c else 0
        budget = c["budget_cents"] if c else 0
        sugg = [
            s
            for s in personal.suggestions(sc, state)
            if s["status"] == "proposed" and s["id"] == f"budget-{category.replace('_', '-')}"
        ]
        txs = [t for t in personal.transactions(sc, state) if t["category"] == category]
        this_month = [t for t in txs if t["date"][:7] == m["label"]]
        data = {
            "category": category,
            "label": _cat_label(ctx, category),
            "month": m["label"],
            "spent_cents": spent,
            "last_month_cents": last,
            "budget_cents": budget,
            "count": len(this_month),
            "days_left": m["days_left"],
            "suggestion": (
                {
                    "id": sugg[0]["id"],
                    "title": ctx.t(sugg[0]["title"], sugg[0]["title_el"]),
                    "yearly_saving_cents": sugg[0]["yearly_saving_cents"],
                }
                if sugg
                else None
            ),
            "top_merchants": _top_merchants(this_month),
        }
        cards = [
            metric(
                ctx.t(f"{data['label']} this month", f"{data['label']} αυτόν τον μήνα"),
                -spent,
                None,
                "warn" if (budget and spent > budget) or (last and spent > last * 1.2) else None,
            ),
        ]
        if data["top_merchants"]:
            cards.append(
                list_card(
                    ctx.t("Where it went", "Πού πήγαν"),
                    [item(name, None, -cents) for name, cents in data["top_merchants"]],
                )
            )
        actions = []
        if sugg:
            s = sugg[0]
            actions.append(
                call(
                    ctx.t(s["action_label"], s["action_label_el"]),
                    f"/personal/suggestions/{s['id']}/approve",
                    ctx.t("Done", "Έγινε"),
                )
            )
        actions.append(nav(ctx.t("Open spending", "Άνοιγμα εξόδων"), "/personal/spending"))
        return ToolResult(data, cards, actions)

    data = {
        "month": m["label"],
        "income_cents": m["income_cents"],
        "spent_cents": m["spent_cents"],
        "saved_cents": m["saved_cents"],
        "savings_rate_pct": m["savings_rate_pct"],
        "days_left": m["days_left"],
        "top": [
            {
                "key": c["key"],
                "label": _cat_label(ctx, c["key"]),
                "spent_cents": c["spent_cents"],
                "last_month_cents": c["last_month_cents"],
            }
            for c in cats[:3]
        ],
    }
    cards = [
        metric(ctx.t("Spent this month", "Έξοδα αυτόν τον μήνα"), -m["spent_cents"]),
        list_card(
            ctx.t("Top categories", "Μεγαλύτερες κατηγορίες"),
            [
                item(
                    _cat_label(ctx, c["key"]),
                    ctx.t(
                        f"last month {eur(c['last_month_cents'])}",
                        f"τον προηγούμενο μήνα {eur(c['last_month_cents'], 'el')}",
                    ),
                    -c["spent_cents"],
                )
                for c in cats[:5]
            ],
        ),
    ]
    actions = [nav(ctx.t("Open spending", "Άνοιγμα εξόδων"), "/personal/spending")]
    return ToolResult(data, cards, actions)


def _top_merchants(txs: list[dict], n: int = 3) -> list[tuple[str, int]]:
    by: dict[str, int] = {}
    for t in txs:
        by[t["merchant"]] = by.get(t["merchant"], 0) - t["amount_cents"]
    return sorted(by.items(), key=lambda kv: -kv[1])[:n]


def _suggestion_action(ctx: Ctx, s: dict) -> dict:
    return call(
        ctx.t(s["action_label"], s["action_label_el"]),
        f"/personal/suggestions/{s['id']}/approve",
        ctx.t("Done", "Έγινε"),
    )


def personal_subscriptions(ctx: Ctx) -> ToolResult:
    """Active subscriptions with flags (unused, duplicate, price rise) and the fixes on offer."""
    sc, state = ctx.personal()
    subs = personal.subscriptions(state, sc)
    open_ = [
        s for s in personal.suggestions(sc, state)
        if s["status"] == "proposed" and s["kind"] in ("cancel_subscription", "switch_plan")
    ]  # fmt: skip
    data = {
        "monthly_total_cents": sum(s["monthly_cents"] for s in subs),
        "subscriptions": subs,
        "suggestions": [
            {
                "id": s["id"],
                "title": ctx.t(s["title"], s["title_el"]),
                "yearly_saving_cents": s["yearly_saving_cents"],
            }
            for s in open_
        ],
    }
    flag_words = {
        "unused": ctx.t("unused", "δεν χρησιμοποιείται"),
        "duplicate": ctx.t("paid twice", "διπλή χρέωση"),
        "price_rise": ctx.t("price went up", "ακρίβυνε"),
    }
    cards = [
        list_card(
            ctx.t("Subscriptions", "Συνδρομές"),
            [
                item(s["merchant"], flag_words.get(s["flag"] or ""), -s["monthly_cents"])
                for s in subs[:8]
            ],
        )
    ]
    actions = [_suggestion_action(ctx, s) for s in open_[:MAX_LIST]]
    actions.append(nav(ctx.t("Open savings", "Άνοιγμα αποταμίευσης"), "/personal/save"))
    return ToolResult(data, cards, actions)


def personal_savings(ctx: Ctx) -> ToolResult:
    """Savings suggestions still open (with approve buttons) and what they add up to a year."""
    sc, state = ctx.personal()
    sugg = personal.suggestions(sc, state)
    open_ = [s for s in sugg if s["status"] == "proposed"]
    data = {
        "yearly_total_cents": sum(s["yearly_saving_cents"] for s in open_),
        "suggestions": [
            {
                "id": s["id"],
                "kind": s["kind"],
                "title": ctx.t(s["title"], s["title_el"]),
                "yearly_saving_cents": s["yearly_saving_cents"],
            }
            for s in open_
        ],
        "decided": sum(1 for s in sugg if s["status"] != "proposed"),
    }
    cards = []
    if open_:
        cards.append(
            list_card(
                ctx.t("Ways to save (a year)", "Τρόποι εξοικονόμησης (τον χρόνο)"),
                [
                    item(ctx.t(s["title"], s["title_el"]), None, s["yearly_saving_cents"])
                    for s in open_[:MAX_LIST]
                ],
            )
        )
    actions = [_suggestion_action(ctx, s) for s in open_[:MAX_LIST]]
    actions.append(nav(ctx.t("Open savings", "Άνοιγμα αποταμίευσης"), "/personal/save"))
    return ToolResult(data, cards, actions)


def personal_safety_net(ctx: Ctx) -> ToolResult:
    """Emergency fund: months of essential costs covered vs the six-month target."""
    sc, state = ctx.personal()
    ef = personal.savings(sc, state)["emergency_fund"]
    move = next(
        (
            s
            for s in personal.suggestions(sc, state)
            if s["status"] == "proposed" and s["kind"] == "move_idle_cash"
        ),
        None,
    )
    data = {**ef, "missing_cents": max(0, ef["target_cents"] - ef["current_cents"]),
            "move_idle_cash": ({"id": move["id"], "title": ctx.t(move["title"], move["title_el"])} if move else None)}  # fmt: skip
    tone = (
        "good"
        if ef["months_covered"] >= ef["target_months"]
        else ("warn" if ef["months_covered"] >= 3 else "bad")
    )
    cards = [
        metric(ctx.t("Safety net", "Αποθεματικό ασφαλείας"), ef["current_cents"], None, tone),
        metric(ctx.t("Six-month target", "Στόχος έξι μηνών"), ef["target_cents"]),
    ]
    actions = [_suggestion_action(ctx, move)] if move else []
    actions.append(nav(ctx.t("Open savings", "Άνοιγμα αποταμίευσης"), "/personal/save"))
    return ToolResult(data, cards, actions)


def personal_goals(ctx: Ctx) -> ToolResult:
    """Savings goals: saved so far, target, monthly amount needed, on track or not."""
    sc, state = ctx.personal()
    goals = personal.goals(sc, state)
    data = {"goals": goals}
    cards = []
    if goals:
        cards.append(
            list_card(
                ctx.t("Your goals", "Οι στόχοι σας"),
                [
                    item(
                        g["name"],
                        ctx.t(
                            f"{eur(g['saved_cents'])} of {eur(g['target_cents'])} by {day(date.fromisoformat(g['target_date']))}",
                            f"{eur(g['saved_cents'], 'el')} από {eur(g['target_cents'], 'el')} έως {day(date.fromisoformat(g['target_date']), 'el')}",
                        ),
                        g["monthly_needed_cents"],
                    )
                    for g in goals[:MAX_LIST]
                ],
            )
        )
    actions = [nav(ctx.t("Open goals", "Άνοιγμα στόχων"), "/personal/save")]
    return ToolResult(data, cards, actions)


def personal_invest(ctx: Ctx, amount_cents: int | None = None) -> ToolResult:
    """What fits the investor profile, how much is safe to invest, and the expected return."""
    sc, state = ctx.personal()
    inv = personal.invest(sc, state)
    fitting = [p for p in inv["products"] if p["fits"]]
    usable = [p for p in fitting if amount_cents is None or p["min_cents"] <= amount_cents]
    data = {
        "amount_cents": amount_cents,
        "investable_cents": inv["investable_cents"],
        "breakdown": inv["investable_breakdown"],
        "profile": inv["profile"],
        "allocation": [
            {"label": ctx.t(a["label"], a["label_el"]), "pct": a["pct"]} for a in inv["allocation"]
        ],
        "expected_return_pct": inv["expected_return_pct"],
        "fitting_products": [
            {
                "id": p["id"],
                "name": ctx.t(p["name"], p["name_el"]),
                "risk": p["risk"],
                "expected_return_pct": p["expected_return_pct"],
                "min_cents": p["min_cents"],
            }
            for p in usable
        ],
        "disclaimer": ctx.t(inv["disclaimer"], inv["disclaimer_el"]),
    }
    if amount_cents:
        rate = inv["expected_return_pct"] / 100
        data["in_10_years_cents"] = round(amount_cents * (1 + rate) ** 10)
    cards = [
        metric(
            ctx.t("Safe to invest now", "Μπορείτε να επενδύσετε τώρα"),
            inv["investable_cents"],
            None,
            "warn" if amount_cents and amount_cents > inv["investable_cents"] else "good",
        ),  # fmt: skip
        list_card(
            ctx.t("Suggested mix", "Προτεινόμενη κατανομή"),
            [item(ctx.t(a["label"], a["label_el"]), f"{a['pct']}%") for a in inv["allocation"]],
        ),
    ]
    if usable:
        cards.append(
            list_card(
                ctx.t("Fits your profile", "Ταιριάζουν στο προφίλ σας"),
                [
                    item(
                        ctx.t(p["name"], p["name_el"]),
                        ctx.t(
                            f"about {p['expected_return_pct']}% a year",
                            f"περίπου {str(p['expected_return_pct']).replace('.', ',')}% τον χρόνο",
                        ),
                    )  # fmt: skip
                    for p in usable[:4]
                ],
            )
        )
    actions = [nav(ctx.t("Open investing", "Άνοιγμα επενδύσεων"), "/personal/invest")]
    return ToolResult(data, cards, actions)


def prepare_goal(ctx: Ctx, name: str, target_cents: int, target_date: date) -> ToolResult:
    """Works out a new savings goal (monthly amount, fits the budget?) and offers to create it."""
    sc, state = ctx.personal()
    m = personal.metrics(sc, state)
    existing = personal.goals(sc, state, m)
    capacity = max(0, int(m["avg_saved"]) - sum(g["monthly_needed_cents"] for g in existing))
    months = personal.months_until(ctx.today, target_date)
    monthly = -(-target_cents // months)
    data = {
        "name": name,
        "target_cents": target_cents,
        "target_date": target_date.isoformat(),
        "months": months,
        "monthly_cents": monthly,
        "spare_monthly_cents": capacity,
        "fits": monthly <= capacity,
        "error": "past_date" if target_date <= ctx.today else None,
    }
    cards = [
        metric(
            ctx.t(f"{name}: save each month", f"{name}: αποταμίευση τον μήνα"),
            monthly,
            target_date,
            "good" if monthly <= capacity else "warn",
        ),  # fmt: skip
    ]
    actions = []
    if target_date > ctx.today and 1_000 <= target_cents <= 100_000_000:
        actions.append(
            call(
                ctx.t(f"Create goal: {name}", f"Δημιουργία στόχου: {name}"),
                "/personal/goals",
                ctx.t("Goal created", "Ο στόχος δημιουργήθηκε"),
                body={
                    "name": name[:60],
                    "target_cents": target_cents,
                    "target_date": target_date.isoformat(),
                },
            )
        )
    actions.append(nav(ctx.t("Open goals", "Άνοιγμα στόχων"), "/personal/save"))
    return ToolResult(data, cards, actions)


def personal_afford(ctx: Ctx, label: str, amount_cents: int) -> ToolResult:
    """A personal purchase against the current account after the next 30 days of payments."""
    sc, state = ctx.personal()
    inv = personal.invest(sc, state)
    b = inv["investable_breakdown"]
    spare = b["current_cents"] - b["next_30_days_cents"]
    comfortable = spare - b["emergency_topup_cents"]
    verdict = "yes" if amount_cents <= comfortable else ("tight" if amount_cents <= spare else "no")
    data = {
        "label": label,
        "amount_cents": amount_cents,
        "verdict": verdict,
        "current_cents": b["current_cents"],
        "next_30_days_cents": b["next_30_days_cents"],
        "spare_cents": spare,
        "comfortable_cents": max(0, comfortable),
        "left_after_cents": spare - amount_cents,
    }
    cards = [
        {
            "type": "afford",
            "verdict": verdict,
            "label": label,
            "amount_cents": amount_cents,
            "lowest_cents": spare - amount_cents,
            "alternatives": [],
        }
    ]
    actions = [nav(ctx.t("Open personal overview", "Άνοιγμα προσωπικής επισκόπησης"), "/personal")]
    if verdict != "yes":
        actions.insert(0, loan_options_nav(ctx, label, amount_cents))
    return ToolResult(data, cards, actions)


# ---- Offers (both sides) ------------------------------------------------------------------
def offers_page(ctx: Ctx) -> str:
    return "/personal/offers" if ctx.workspace == "personal" else "/offers"


def _unit_price(ctx: Ctx, o: dict) -> str:
    return f"{ctx.eur(o['unit_price_cents'])}/{ctx.t(o['unit'], o['unit_el'])}"


def quote_action(ctx: Ctx, i: dict) -> dict:
    return call(
        ctx.t(
            f"Request a quote via Jinius: {i['candidate']['supplier']}",
            f"Αίτημα προσφοράς μέσω Jinius: {i['candidate']['supplier']}",
        ),
        f"/offers/savings/{i['id']}/switch",
        ctx.t("Quote requested", "Το αίτημα στάλθηκε"),
    )


def cost_savings(ctx: Ctx, category: str | None = None) -> ToolResult:
    """Cheaper same-quality suppliers for what is bought today, with yearly savings and
    "Request a quote via Jinius" buttons (a quote request, never an order or a payment)."""
    provider = get_offers_provider()
    out = offers_router.savings_for(
        ctx.db, provider, ctx.workspace, offers_router.read_state(ctx.db)
    )
    items = out["items"]
    if category:
        items = [i for i in items if i["category"] == category]
    open_ = [i for i in items if i["status"] == "open"]
    data = {
        "workspace": ctx.workspace,
        "category": category,
        "total_year_cents": out["total_year_cents"],
        "open_year_cents": sum(i["saving_year_cents"] for i in open_),
        "items": [
            {
                "id": i["id"],
                "category": i["category"],
                "label": ctx.t(i["label"], i["label_el"]),
                "current_supplier": i["current"]["supplier"],
                "current_unit_price_cents": i["current"]["unit_price_cents"],
                "candidate_supplier": i["candidate"]["supplier"],
                "candidate_unit_price_cents": i["candidate"]["unit_price_cents"],
                "unit": ctx.t(i["candidate"]["unit"], i["candidate"]["unit_el"]),
                "saving_year_cents": i["saving_year_cents"],
                "saving_pct": i["saving_pct"],
                "status": i["status"],
                "reasons": ctx.t("; ".join(i["reasons"]), "· ".join(i["reasons_el"])),
            }
            for i in items
        ],
        "source_note": ctx.t(out["source_note"], out["source_note_el"]),
    }
    status_word = {
        "switched": ctx.t("quote requested", "ζητήθηκε προσφορά"),
        "dismissed": ctx.t("dismissed", "απορρίφθηκε"),
    }
    cards = []
    if items:
        cards.append(
            list_card(
                ctx.t("Same quality, cheaper (a year)", "Ίδια ποιότητα, φθηνότερα (τον χρόνο)"),
                [
                    item(
                        f"{ctx.t(i['label'], i['label_el'])}: {i['current']['supplier']} → "
                        f"{i['candidate']['supplier']}",
                        status_word.get(i["status"])
                        or f"{_unit_price(ctx, i['current'])} → {_unit_price(ctx, i['candidate'])}",
                        i["saving_year_cents"],
                    )
                    for i in items[:MAX_LIST]
                ],
            )
        )
    actions = [quote_action(ctx, i) for i in open_[:MAX_LIST]]
    actions.append(nav(ctx.t("Open offers", "Άνοιγμα προσφορών"), offers_page(ctx)))
    return ToolResult(data, cards, actions)


def _offer_detail(ctx: Ctx, o: dict) -> str:
    n = o["delivery_days"]
    rating_el = f"{o['rating']:.1f}".replace(".", ",")
    when_en = "same-day delivery" if n == 0 else f"delivery in {n} day{'s' if n != 1 else ''}"
    when_el = "παράδοση αυθημερόν" if n == 0 else f"παράδοση σε {n} {'μέρες' if n != 1 else 'μέρα'}"
    return ctx.t(f"rated {o['rating']:.1f}, {when_en}", f"βαθμολογία {rating_el}, {when_el}")


def offers_search(
    ctx: Ctx, query: str, category: str | None = None, max_cents: int | None = None
) -> ToolResult:
    """Offers for a product, cheapest first (top 3 in the card)."""
    provider = get_offers_provider()
    q = query
    if category and offers_engine.detect_category(query) != category:
        q = offers_engine.category_label(category, "en")
    out = offers_engine.search(provider, q, ctx.workspace, max_cents)
    results = out["results"]
    top = results[:3]
    data = {
        "query": query,
        "category": out["category"],
        "count": len(results),
        "results": [
            {
                "id": o["id"],
                "supplier": o["supplier"],
                "product": ctx.t(o["product"], o["product_el"]),
                "unit_price_cents": o["unit_price_cents"],
                "unit": ctx.t(o["unit"], o["unit_el"]),
                "rating": o["rating"],
                "delivery_days": o["delivery_days"],
                "best": o["best"],
            }
            for o in results[:MAX_LIST]
        ],
        "source_note": ctx.t(out["source_note"], out["source_note_el"]),
    }
    cards = []
    if top:
        title = offers_engine.category_label(out["category"], ctx.lang) or query
        cards.append(
            list_card(
                ctx.t(f"Best prices: {title}", f"Καλύτερες τιμές: {title}"),
                [
                    item(
                        f"{o['supplier']}: {ctx.t(o['product'], o['product_el'])}",
                        _offer_detail(ctx, o),
                        o["unit_price_cents"],
                    )
                    for o in top
                ],
            )
        )
    actions = [nav(ctx.t("Compare all offers", "Σύγκριση όλων των προσφορών"), offers_page(ctx))]
    return ToolResult(data, cards, actions)


AFFORD_ITEM_CATEGORY = {"Oven": "oven", "Mixer": "mixer", "Laptop": "laptop", "Phone": "phone"}


def cheaper_hint(ctx: Ctx, item_en: str | None, amount_cents: int) -> tuple[str, dict] | None:
    """For "can I afford X": the cheapest comparable offer when it costs less than X."""
    category = AFFORD_ITEM_CATEGORY.get(item_en or "")
    if not category:
        return None
    o = offers_engine.cheapest_comparable(
        get_offers_provider(), category, ctx.workspace, amount_cents
    )
    if o is None:
        return None
    text = ctx.t(
        f"{o.supplier} has a comparable one for {ctx.eur(o.unit_price_cents)}: {o.product}.",
        f"Η {o.supplier} έχει αντίστοιχο για {ctx.eur(o.unit_price_cents)}: {o.product_el}.",
    )
    return text, nav(ctx.t("Compare offers", "Σύγκριση προσφορών"), offers_page(ctx))


async def growth(ctx: Ctx) -> ToolResult:
    """The growth package (equipment loan for the oven + Jinius Marketplace + Tenders), read only.

    The apply action posts to /financing/growth/apply after the owner confirms; it never changes
    the forecast."""
    from app.growth.plan import LEVERS, Assumptions
    from app.routers import growth as growth_router

    plan = await growth_router._plan(ctx.db, ctx.bank, ctx.jinius, Assumptions())
    application = growth_router.get_application(ctx.db)
    s, loan = plan.summary, plan.loan
    bridge = any(r.kind == "financing" for r in service.active_adjustments(ctx.db, source="agent"))
    data = {
        "loan_amount_cents": loan.amount_cents,
        "term_months": loan.term_months,
        "monthly_cents": loan.monthly_cents,
        "apr": loan.apr,
        "gain_year_cents": s.gain_year_cents,
        "repayments_year_cents": s.repayments_year_cents,
        "net_year_cents": s.net_year_cents,
        "coverage": s.coverage,
        "payback_months": s.payback_months,
        "bridge_applied": bridge,
        "application_ref": application.ref if application else None,
    }
    cards = [
        metric(
            ctx.t(
                "Extra cash in year 1, after repayments",
                "Επιπλέον μετρητά τον 1ο χρόνο, μετά τις δόσεις",
            ),
            s.net_year_cents,
            tone="good",
        )
    ]
    actions = []
    if not application:
        actions.append(
            call(
                ctx.t("Apply for the growth package", "Αίτηση για το πακέτο ανάπτυξης"),
                "/financing/growth/apply",
                ctx.t("Application sent", "Η αίτηση στάλθηκε"),
                body={"levers": list(LEVERS)},
            )
        )
    actions.append(
        nav(ctx.t("Get pre-approved for the oven", "Προέγκριση για τον φούρνο"),
            f"/loans?purpose={ctx.t('Deck oven', 'Φούρνος')}&amount={loan.amount_cents}")
    )  # fmt: skip
    actions.append(nav(ctx.t("See the full plan", "Δείτε όλο το πλάνο"), "/financing#grow"))
    return ToolResult(data, cards, actions)


# ---- City (both sides) ------------------------------------------------------------------
def city_fees(ctx: Ctx) -> ToolResult:
    """What the business (or household) owes Nicosia Municipality: yearly fees with due dates,
    read only. The pay action schedules a Bank of Cyprus payment after the owner confirms."""
    from app.signals import city_fees as fees_mod

    payer = "household" if ctx.workspace == "personal" else "business"
    out = fees_mod.build(ctx.today, payer, ctx.lang, fees_mod.payments(ctx.db))
    items = out.items
    open_items = [i for i in items if i.status != "scheduled"]
    data = {
        "payer": payer,
        "payee": out.payee,
        "total_cents": out.total_cents,
        "next_due": out.next_due.isoformat() if out.next_due else None,
        "items": [
            {
                "id": i.id,
                "name": i.name,
                "amount_cents": i.amount_cents,
                "due": i.due.isoformat(),
                "status": i.status,
                "estimate": i.estimate,
            }
            for i in items
        ],
        "in_forecast": False,
        "not_owed": [n.reason for n in out.not_owed],
    }
    cards = []
    if items:
        cards.append(
            list_card(
                ctx.t("What you owe Nicosia Municipality", "Τι οφείλετε στον Δήμο Λευκωσίας"),
                [
                    item(
                        i.name,
                        ctx.t(f"Due {ctx.day(i.due)}", f"Λήγει {ctx.day(i.due)}")
                        + (
                            ctx.t(" · scheduled", " · προγραμματισμένο")
                            if i.status == "scheduled"
                            else ""
                        ),
                        i.amount_cents,
                    )
                    for i in items[:MAX_LIST]
                ],
            )
        )
    actions = []
    if open_items:
        first = open_items[0]
        actions.append(
            call(
                ctx.t(
                    f"Schedule {first.name} via Bank of Cyprus",
                    f"Προγραμματισμός: {first.name} μέσω Τράπεζας Κύπρου",
                ),
                f"/city/fees/{first.id}/pay",
                ctx.t("Scheduled", "Προγραμματίστηκε"),
                body={"method": "boc"},
            )
        )
    if ctx.workspace != "personal":
        actions.append(
            nav(ctx.t("See the city calendar", "Δείτε το ημερολόγιο της πόλης"), "/city#owe")
        )
    return ToolResult(data, cards, actions)


async def city_weather(ctx: Ctx) -> ToolResult:
    """Weather risk on takings from the Met Department's real 5-day forecast, read only and
    separate from the base forecast."""
    from app.routers import city as city_router

    w = await city_router.weather(ctx.db, ctx.bank, ctx.jinius, ctx.lang)  # type: ignore[arg-type]
    wet = [d for d in w.days if d.effect_cents < 0]
    data = {
        "summary": w.summary,
        "total_effect_cents": w.total_effect_cents,
        "in_forecast": False,
        "days": [
            {"date": d.date.isoformat(), "rain_mm": d.rain_mm, "effect_cents": d.effect_cents}
            for d in w.days
        ],
    }
    cards = (
        [
            list_card(
                ctx.t("Rain and your takings", "Βροχή και εισπράξεις"),
                [
                    item(
                        ctx.day(d.date),
                        ctx.t(f"{d.rain_mm:g} mm rain", f"{d.rain_mm:g} mm βροχή"),
                        d.effect_cents,
                    )
                    for d in wet[:MAX_LIST]
                ],
            )
        ]
        if wet
        else []
    )
    return ToolResult(
        data, cards, [nav(ctx.t("See the city page", "Δείτε τη σελίδα της πόλης"), "/city")]
    )


async def next_actions(ctx: Ctx, limit: int = 3) -> ToolResult:
    """The top next best actions (app/actions): Bank of Cyprus, Jinius and JCC steps that help
    this customer now, free fixes before loans, each one tap away (the owner confirms)."""
    from app.actions import engine as actions_engine

    ws = "personal" if ctx.workspace == "personal" else "business"
    lang = "el" if ctx.lang == "el" else "en"
    out = await actions_engine.next_actions(ctx.db, ctx.bank, ctx.jinius, ws, lang, limit=limit)
    acts = [
        nav(a.cta, a.href)
        if a.href
        else call(a.title, a.path or "", a.done, a.body, a.method or "POST")
        for a in out.actions
    ]
    cards = (
        [
            list_card(
                ctx.t("Next best moves", "Επόμενες καλύτερες κινήσεις"),
                [item(a.title, a.why, a.amount_cents) for a in out.actions],
            )
        ]
        if out.actions
        else []
    )
    data = {
        "actions": [
            {
                "title": a.title,
                "why": a.why,
                "partner": a.partner,
                "benefit": a.benefit_label,
                "due_date": a.due_date.isoformat() if a.due_date else None,
            }
            for a in out.actions
        ]
    }
    return ToolResult(data=data, cards=cards, actions=acts)
