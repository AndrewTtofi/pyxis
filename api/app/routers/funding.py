# ruff: noqa: E501  (bilingual prose templates)
"""Cash or loan? and Can I hire? (app/funding).

GET endpoints are read only. `POST /funding/accept` is the owner's tap on the Funding agent's
proposal: it is stored as the agent's proposal and approved (audited as proposed by the agent,
approved by the owner, executed), which creates the guided plan; the first step is the Bank of
Cyprus pre-approval, which still needs the consent screen. Nothing is borrowed here.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents import funding as funding_agent
from app.agents import orchestrator
from app.agents.orchestrator import ProposalError
from app.db import get_db
from app.funding import engine as E
from app.funding import service
from app.funding import steps as funding_steps  # noqa: F401 - registers the automatic checks
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.plans_guided import service as guided
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/funding", tags=["funding"])
DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
Purchase = Literal["oven", "custom"]
Lang = Literal["en", "el"]
MAX_CENTS = 50_000_000


def _check(purchase: str, amount_cents: int | None) -> None:
    if purchase == "custom" and not amount_cents:
        raise HTTPException(status_code=422, detail="Say how much it costs")
    if amount_cents is not None and amount_cents < service.MIN_PURCHASE_CENTS:
        raise HTTPException(
            status_code=422, detail="Cash or loan is for purchases of €1,000 and up"
        )


async def _compare(db, bank, jinius, **kw) -> E.Comparison:
    try:
        return await service.compare(db, bank, jinius, **kw)
    except BankApiError as e:
        raise _bank_error(e) from e


@router.get("/compare", response_model=E.Comparison)
async def compare(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    purchase: Purchase = "oven",
    label: Annotated[str | None, Query(max_length=120)] = None,
    amount_cents: Annotated[int | None, Query(gt=0, le=MAX_CENTS)] = None,
    on: Annotated[date | None, Query(alias="date")] = None,
    salary_cents: Annotated[int | None, Query(ge=50_000, le=1_000_000)] = None,
    lang: Lang = "en",
) -> E.Comparison:
    """Pay cash or borrow from Bank of Cyprus, side by side over 12 months."""
    active_connection(db)
    _check(purchase, amount_cents)
    return await _compare(db, bank, jinius, purchase=purchase, label=label, amount_cents=amount_cents,
                          on=on, salary_cents=salary_cents, lang=lang)  # fmt: skip


@router.get("/hire", response_model=E.HirePlan)
async def hire(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    salary_cents: Annotated[int | None, Query(ge=50_000, le=1_000_000)] = None,
    with_oven: bool = True,
) -> E.HirePlan:
    """Can I hire a baker? Cost (Cyprus rules, indicative), extra sales, payback and cash needed."""
    active_connection(db)
    try:
        out = await service.hire(db, bank, jinius, salary_cents=salary_cents, with_oven=with_oven)
    except BankApiError as e:
        raise _bank_error(e) from e
    return out["hire"]


class Nudge(BaseModel):
    show: bool
    recommendation: Literal["cash", "loan"] | None = None
    text: str = ""
    text_el: str = ""
    href: str = "/funding"


def nudge_for(c: E.Comparison, href: str) -> Nudge:
    if c.recommendation == "loan":
        hm = c.loan.hire_month
        if hm and c.hire and c.hire.pays_for_itself:
            en = f"Pyxis suggests: borrow and keep your cash. You could hire a baker {E.in_month(E.month_starts([hm])[0], 'en')}."
            el = f"Η Pyxis προτείνει: δάνειο, και κρατήστε τα μετρητά σας. Θα μπορούσατε να προσλάβετε αρτοποιό {E.in_month(E.month_starts([hm])[0], 'el')}."
        else:
            en = f"Pyxis suggests: borrow and keep your cash working ({E.eur(c.net_vs_cash_cents)} more by year end)."
            el = f"Η Pyxis προτείνει: δάνειο, ώστε τα μετρητά σας να δουλεύουν ({E.eur(c.net_vs_cash_cents, 'el')} περισσότερα ως το τέλος του χρόνου)."
    else:
        en = "Pyxis suggests: pay cash. A loan would cost more than your cash can earn."
        el = "Η Pyxis προτείνει: πληρωμή μετρητοίς. Ένα δάνειο θα κόστιζε περισσότερα από όσα αποδίδουν τα μετρητά σας."
    return Nudge(show=True, recommendation=c.recommendation, text=en, text_el=el, href=href)


@router.get("/nudge", response_model=Nudge)
async def nudge(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    context: Literal["oven", "growth", "afford", "inventory"] = "oven",
    label: Annotated[str | None, Query(max_length=120)] = None,
    amount_cents: Annotated[int | None, Query(gt=0, le=MAX_CENTS)] = None,
    on: Annotated[date | None, Query(alias="date")] = None,
) -> Nudge:
    """One line for the oven (Inventory, growth plan) or a "Can I afford it?" of €1,000 and up."""
    active_connection(db)
    if context == "afford" or label:
        if not amount_cents or amount_cents < service.MIN_PURCHASE_CENTS:
            return Nudge(show=False)
        c = await _compare(db, bank, jinius, purchase="custom", label=label or "Purchase",
                           amount_cents=amount_cents, on=on)  # fmt: skip
        from urllib.parse import urlencode

        q = {"purchase": "custom", "label": label or "Purchase", "amount": amount_cents}
        if on:
            q["date"] = on.isoformat()
        return nudge_for(c, f"/funding?{urlencode(q)}")
    c = await _compare(db, bank, jinius, purchase="oven")
    return nudge_for(c, "/funding")


@router.get("/agent")
async def agent(db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    """The Funding agent's current proposal for the oven (worked out now, not stored), or null."""
    active_connection(db)
    c = await _compare(db, bank, jinius, purchase="oven")
    d = funding_agent.draft_for(c)
    plan = guided.active(db, "business")
    db.commit()
    accepted = plan is not None and plan.kind == funding_steps.KIND
    if d is None:
        return {"proposal": None, "accepted": accepted, "recommendation": c.recommendation,
                "headline": c.headline, "headline_el": c.headline_el}  # fmt: skip
    return {
        "proposal": {"agent": d.agent, "kind": d.kind, "title": d.title, "title_el": d.title_el,
                     "rationale": d.rationale, "rationale_el": d.rationale_el,
                     "payload": d.payload},
        "accepted": accepted,
        "recommendation": c.recommendation,
        "headline": c.headline,
        "headline_el": c.headline_el,
        "guided_plan_id": plan.id if accepted and plan else None,
    }  # fmt: skip


class AcceptIn(BaseModel):
    purchase: Purchase = "oven"
    label: str | None = Field(default=None, max_length=120)
    amount_cents: int | None = Field(default=None, gt=0, le=MAX_CENTS)
    on: date | None = Field(default=None, alias="date")

    model_config = {"populate_by_name": True}


@router.post("/accept")
async def accept(body: AcceptIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    """The owner accepts Pyxis's advice: the Funding agent's proposal is stored and approved
    (audited), and a guided plan is created. The loan itself still needs pre-approval and consent."""
    conn = active_connection(db)
    _check(body.purchase, body.amount_cents)
    c = await _compare(db, bank, jinius, purchase=body.purchase, label=body.label,
                       amount_cents=body.amount_cents, on=body.on)  # fmt: skip
    d = funding_agent.draft_for(c)
    if d is None:
        raise HTTPException(status_code=409, detail="Pyxis recommends paying cash for this")
    existing = guided.active(db, "business")
    if existing is not None and existing.dedupe_key == d.dedupe_key:
        db.commit()
        return {"proposal_id": None, "plan": guided.plan_out(existing)}
    try:
        p = await orchestrator.create_and_approve(db, d, bank, jinius, conn.subscription_id)
    except ProposalError as e:
        if e.status_code == 409:  # approved before: hand back its plan
            plan = guided.active(db, "business")
            if plan is not None:
                return {"proposal_id": None, "plan": guided.plan_out(plan)}
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    except BankApiError as e:
        raise _bank_error(e) from e
    if p.status != "executed":
        raise HTTPException(status_code=502, detail=(p.result or {}).get("error", "Not done"))
    plan = guided.get(db, int(p.result["guided_plan_id"]))
    return {"proposal_id": p.id, "plan": guided.plan_out(plan)}


@router.get("/check-in")
async def check_in(db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    """After the first month: real card sales against the plan (Pyxis compares, nothing changes)."""
    active_connection(db)
    plan = guided.active(db, "business")
    db.commit()
    if plan is None or plan.kind != funding_steps.KIND:
        return {"status": "no_plan"}
    from app.forecast.engine import categorise

    ctx = plan.data.get("context", {})
    since = date.fromisoformat(ctx["purchase"]["date"])
    due = since + timedelta(days=30)
    f, gp, inputs = await service.facts(db, bank, jinius)
    if inputs.today < due:
        return {"status": "waiting", "from": due.isoformat(),
                "text": f"Pyxis checks your sales from {due.day} {E.MONTHS_EN[due.month - 1]}, a month after the oven arrives.",
                "text_el": f"Η Pyxis ελέγχει τις πωλήσεις σας από τις {due.day} {E.MONTHS_EL[due.month - 1]}, έναν μήνα μετά τον φούρνο."}  # fmt: skip
    window = [
        t
        for t in inputs.history
        if since <= t.posting_date < inputs.today and categorise(t) == "card_sales"
    ]
    days = max(1, (inputs.today - since).days)
    actual_month = round(sum(t.amount_cents for t in window) / days * 365.25 / 12)
    planned_month = round(
        f.stats.avg_sales_month
        * (1 + gp.levers[0].assumptions["uplift_pct"] / 100 * f.stats.peak_share)
    )
    on_track = actual_month >= planned_month
    return {"status": "ready", "actual_month_cents": actual_month, "planned_month_cents": planned_month,
            "on_track": on_track,
            "text": "Sales are on track with the plan." if on_track else "Sales are below the plan: Pyxis will look at why with you.",
            "text_el": "Οι πωλήσεις πάνε σύμφωνα με το πλάνο." if on_track else "Οι πωλήσεις είναι κάτω από το πλάνο: η Pyxis θα δει μαζί σας γιατί."}  # fmt: skip
