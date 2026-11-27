# ruff: noqa: E501  (bilingual product names)
"""Cash or loan? — gathers the facts from the engines the other pages use, then calls engine.py.

- the cash path: the live forecast (plan + what-ifs) and the growth plan's monthly extension;
- the oven: the growth plan's price, delivery date and extra cash a month (same as Inventory);
- the loan: the Bank of Cyprus equipment loan terms and the smart-loan risk grade (app/loans);
- the hire: the staff average salary from the payroll the bank sees, the business's margin and
  Friday/Saturday share (app/growth/plan.history_stats);
- the Jinius order: the biggest open sales opportunity that needs ingredients up front.
Read only: nothing is saved here.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

from sqlalchemy.orm import Session

from app.agents.banking import EMPLOYEES, _split
from app.agents.financing import APR as BRIDGE_APR
from app.agents.financing import TERM_MONTHS as BRIDGE_TERM
from app.forecast import service
from app.forecast.engine import categorise
from app.funding import engine as E
from app.growth.plan import (
    EQUIPMENT_APR,
    EQUIPMENT_TERM,
    HISTORY_DAYS,
    OVEN_PRICE_CENTS,
    OVEN_UPLIFT_PCT,
    Assumptions,
    GrowthPlan,
    history_stats,
)
from app.integrations.bank.base import BankClient
from app.integrations.jinius.base import JiniusClient
from app.inventory.engine import growth_oven_date
from app.routers.afford import MIN_FLOOR_CENTS, _buffer

MIN_PURCHASE_CENTS = 100_000  # the advisor is for big purchases: €1,000 and up
FIXED = ("payroll", "social_insurance", "rent", "utilities")
EXTRA_KINDS = ("financing", "financing_repayment", "one_off")
OVEN_LABEL = ("Deck oven", "Φούρνος")


def deposit_apr() -> float:
    from app.personal.engine import PRODUCTS

    fd = next((p for p in PRODUCTS if p["id"] == "boc-fd-12"), None)
    return float(fd["expected_return_pct"]) / 100 if fd else 0.02


def staff_invite_href() -> str | None:
    """The staff invitation (staff get Pyxis free + a free BoC salary account), if present."""
    try:
        import app.routers.staff  # noqa: F401
    except ImportError:
        return None
    return "/staff"


def fixed_month(inputs: service.Inputs) -> int:
    start = inputs.today - timedelta(days=HISTORY_DAYS)
    window = [t for t in inputs.history if start <= t.posting_date < inputs.today]
    months = HISTORY_DAYS / (365.25 / 12)
    out = -sum(t.amount_cents for t in window if categorise(t) in FIXED and t.amount_cents < 0)
    return round(out / months)


async def facts(
    db: Session,
    bank: BankClient,
    jinius: JiniusClient,
    inputs: service.Inputs | None = None,
    plan: GrowthPlan | None = None,
) -> tuple[E.PathFacts, GrowthPlan, service.Inputs]:
    """The cash path. Callers that already gathered the inputs or worked out the default growth
    plan (the next best moves) pass them in."""
    from app.routers import growth as growth_router

    inputs = inputs or await growth_router._inputs(db, bank, jinius)
    plan = plan or await growth_router._plan_for(db, inputs, Assumptions())
    current = service.run(inputs, service.adjustments_from_db(db, inputs))
    daily = {date.fromisoformat(p["date"]): p["balance_cents"] for p in current.points}
    horizon_end = max(daily)
    rows = service.active_adjustments(db)
    extra = [(r.on_date, r.amount_cents) for r in rows
             if r.kind in EXTRA_KINDS and r.on_date and r.on_date > horizon_end]  # fmt: skip
    stats = history_stats(inputs.history, inputs.today)
    f = E.PathFacts(
        today=inputs.today,
        daily=daily,
        horizon_end=horizon_end,
        months=plan.months,
        baseline_month_cents=plan.baseline_month_cents,
        extra=extra,
        floor_cents=max(_buffer(db), MIN_FLOOR_CENTS),
        fixed_month_cents=fixed_month(inputs),
        stats=stats,
        headcount=len(EMPLOYEES),
        payroll_month_cents=round(stats.payroll_month),
        entry_salary_cents=min(c for _, _, c in _split(round(stats.payroll_month))),
    )
    return f, plan, inputs


def oven_purchase(plan: GrowthPlan, today: date) -> E.Purchase:
    lever = next(lv for lv in plan.levers if lv.id == "oven")
    return E.Purchase(key="oven", label=OVEN_LABEL[0], label_el=OVEN_LABEL[1],
                      amount_cents=OVEN_PRICE_CENTS, on=growth_oven_date(today),
                      gains_month_cents=list(lever.month_cents), oven=True)  # fmt: skip


def custom_purchase(label: str, amount: int, on: date | None, today: date) -> E.Purchase:
    when = on if on and on > today else today + timedelta(days=7)
    return E.Purchase(key="custom", label=label, label_el=label, amount_cents=amount, on=when,
                      gains_month_cents=[0] * 12)  # fmt: skip


async def loan_terms(
    db: Session, bank: BankClient, jinius: JiniusClient, p: E.Purchase
) -> E.LoanTerms:
    from app.loans import service as loans

    grade, ok = None, True
    try:
        q = await loans.make_quote(db, bank, jinius, workspace="business", purpose=p.label,
                                   amount_cents=p.amount_cents, save=False)  # fmt: skip
        opt = next((o for o in q.options if o.id == f"equipment_{EQUIPMENT_TERM}"), q.options[0])
        grade, ok = opt.risk.grade, opt.risk.submittable
    except Exception:  # noqa: BLE001 - no grade means "the bank decides", not an error
        pass
    pct = f"{EQUIPMENT_APR * 100:.1f}%"
    return E.LoanTerms(
        product=f"Bank of Cyprus equipment loan, {EQUIPMENT_TERM} months, {pct} APR (indicative)",
        product_el=f"Δάνειο εξοπλισμού Τράπεζας Κύπρου, {EQUIPMENT_TERM} μήνες, {pct.replace('.', ',')} ΣΕΠΕ (ενδεικτικά)",
        apr=EQUIPMENT_APR, term_months=EQUIPMENT_TERM, grade=grade, submittable=ok,
    )  # fmt: skip


async def jinius_order(db: Session, bank: BankClient, jinius: JiniusClient) -> E.JiniusOrder | None:
    """The biggest open Jinius order whose ingredients are paid before the customer pays."""
    try:
        from app.opportunities import service as opp

        items = (await opp.list_out(db, bank, jinius)).get("items", [])
    except Exception:  # noqa: BLE001 - no opportunities feed means no Jinius use
        return None
    open_ = [
        o for o in items if o.get("status") == "open" and o.get("flows") and o.get("cost_cents")
    ]
    if not open_:
        return None
    o = max(open_, key=lambda o: int(o.get("margin_cents") or 0))
    return E.JiniusOrder(
        id=o["id"], title=o.get("title", ""), title_el=o.get("title_el", ""),
        margin_cents=int(o.get("margin_cents") or 0),
        flows=[(date.fromisoformat(fl["date"]), int(fl["amount_cents"])) for fl in o["flows"]],
    )  # fmt: skip


def pre_approve_href(p: E.Purchase, lang: str = "en") -> str:
    label = p.label_el if lang == "el" else p.label
    return f"/loans?{urlencode({'purpose': label, 'amount': p.amount_cents})}"


async def compare(
    db: Session,
    bank: BankClient,
    jinius: JiniusClient,
    *,
    purchase: str = "oven",
    label: str | None = None,
    amount_cents: int | None = None,
    on: date | None = None,
    salary_cents: int | None = None,
    lang: str = "en",
    inputs: service.Inputs | None = None,
    plan: GrowthPlan | None = None,
) -> E.Comparison:
    f, plan, inputs = await facts(db, bank, jinius, inputs, plan)
    if purchase == "oven" and not amount_cents:
        p = oven_purchase(plan, inputs.today)
    elif purchase == "oven":
        p = oven_purchase(plan, inputs.today)
        p.amount_cents = int(amount_cents or p.amount_cents)
    else:
        p = custom_purchase(label or "Purchase", int(amount_cents or 0), on, inputs.today)
    terms = await loan_terms(db, bank, jinius, p)
    return E.compare(
        f, p, terms,
        E.Rates(deposit_apr=deposit_apr(), bridge_apr=BRIDGE_APR, bridge_term=BRIDGE_TERM),
        salary=salary_cents,
        jinius=await jinius_order(db, bank, jinius),
        pre_approve_href=pre_approve_href(p, lang),
        staff_invite_href=staff_invite_href(),
        payroll_href="/banking",
    )  # fmt: skip


async def hire(
    db: Session,
    bank: BankClient,
    jinius: JiniusClient,
    *,
    salary_cents: int | None = None,
    with_oven: bool = True,
) -> dict[str, Any]:
    """Can I hire? The hiring planner, on the same path as the oven comparison (so the start
    month is the one the recommended way of paying for the oven allows)."""
    c = await compare(db, bank, jinius, salary_cents=salary_cents)
    f, _, _ = await facts(db, bank, jinius)
    if with_oven:
        h = c.hire
    else:
        starts = E.month_starts(f.months)
        dates = E.eval_dates(f)
        base = E.base_path(f, dates)
        salary = salary_cents or E.default_salary(f)
        k = E.earliest_hire(f, dates, base, starts, salary, None)
        h = E.hire_plan(f, salary=salary, with_oven=False, oven_live=None, start_idx=k,
                        starts=starts, cash_short=k is None, staff_invite_href=staff_invite_href(),
                        payroll_href="/banking", oven_peak_pct=OVEN_UPLIFT_PCT)  # fmt: skip
    return {"hire": h, "comparison": c}
