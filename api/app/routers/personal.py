"""Personal finance (B2C): the owner's own accounts, savings suggestions, goals and investing.

The data is the deterministic demo person (`app/personal/scenario.py`) or, when the personal
source is `import`, the uploaded statement (`app/personal/imported.py`); what the user changes
(decisions, goals, transfers, holdings, invest profile) lives in the single `personal_state`
row. Every change is audited: the agent that proposed it, then the user's decision.
Contract: docs/personal-api.md.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit, funds, locks, metrics, sources
from app.agents.text import day, eur
from app.config import get_settings
from app.db import get_db
from app.integrations import factory
from app.integrations.bank.base import (
    BankClient,
    PaymentRequest,
    PaymentStatus,
    StandingOrderRequest,
    UnsupportedOperation,
)
from app.integrations.bank.boc_sandbox import BankApiError
from app.models import PersonalState
from app.personal import engine
from app.personal.engine import PersonalError
from app.personal.scenario import CATEGORIES
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/personal", tags=["personal"])

DbDep = Annotated[Session, Depends(get_db)]
STATE_ID = 1
MAX_GOAL_CENTS = 100_000_000  # €1m
MAX_ORDER_CENTS = 100_000_000
AGENT_FOR_KIND = {
    "cancel_subscription": "savings_agent",
    "switch_plan": "savings_agent",
    "move_idle_cash": "savings_agent",
    "round_up": "savings_agent",
    "budget": "savings_agent",
}


# ---- Models ---------------------------------------------------------------------------
class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    target_cents: int = Field(ge=1_000, le=MAX_GOAL_CENTS)  # at least €10
    target_date: date

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Give the goal a name")
        return v


class ContributeIn(BaseModel):
    amount_cents: int = Field(gt=0, le=MAX_GOAL_CENTS)


class StandingOrderIn(BaseModel):
    amount_cents: int = Field(ge=1_000, le=1_000_000)  # €10 to €10,000 each time
    frequency: Literal["WEEKLY", "MONTHLY", "QUARTERLY"] = "MONTHLY"


class ProfileIn(BaseModel):
    risk: Literal["cautious", "balanced", "growth"]
    horizon_years: int = Field(ge=1, le=40)
    monthly_cents: int = Field(ge=0, le=1_000_000)


class OrderIn(BaseModel):
    product_id: str = Field(min_length=1, max_length=64)
    amount_cents: int = Field(gt=0, le=MAX_ORDER_CENTS)


# ---- Helpers --------------------------------------------------------------------------
def _today() -> date:
    return get_settings().today("personal")


def _load(db: Session) -> tuple[PersonalState, dict[str, Any]]:
    """The connection check (an imported statement counts), then the state row."""
    active_connection(db, "personal")
    demo = not sources.is_imported(db, "personal")
    row = db.get(PersonalState, STATE_ID)
    if row is None:
        # Two first requests can race (the overview page loads several endpoints at once):
        # create inside a savepoint and fall back to the row the other request made.
        try:
            with db.begin_nested():
                db.add(PersonalState(id=STATE_ID, data=engine.default_state(demo)))
        except IntegrityError:
            pass
        row = db.get(PersonalState, STATE_ID, populate_existing=True)
        assert row is not None
    return row, engine.normalise(row.data, demo)


def _save(row: PersonalState, state: dict[str, Any]) -> None:
    row.data = state
    flag_modified(row, "data")


def _http(e: PersonalError) -> HTTPException:
    return HTTPException(status_code=e.status, detail=e.detail)


def _sc():
    return engine.scenario(_today())


# ---- Read -----------------------------------------------------------------------------
@router.get("/overview")
def overview(db: DbDep) -> dict:
    _, state = _load(db)
    db.commit()
    return engine.overview(_sc(), state)


@router.get("/transactions")
def transactions(
    db: DbDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    category: Annotated[str | None, Query(max_length=32)] = None,
) -> list[dict]:
    _, state = _load(db)
    db.commit()
    if category is not None and category not in CATEGORIES:
        raise HTTPException(status_code=422, detail="Unknown category")
    rows = engine.transactions(_sc(), state)
    if category:
        rows = [r for r in rows if r["category"] == category]
    return rows[:limit]


@router.get("/savings")
def savings(db: DbDep) -> dict:
    _, state = _load(db)
    db.commit()
    return engine.savings(_sc(), state)


@router.get("/invest")
def invest(db: DbDep) -> dict:
    _, state = _load(db)
    db.commit()
    return engine.invest(_sc(), state)


# ---- Suggestions ----------------------------------------------------------------------
@router.post("/suggestions/{sid}/approve")
def approve(sid: str, db: DbDep) -> dict:
    row, state = _load(db)
    sc = _sc()
    try:
        snap, en, el = engine.approve(sc, state, sid)
    except PersonalError as e:
        raise _http(e) from e
    agent = AGENT_FOR_KIND.get(snap["kind"], "savings_agent")
    audit.record(
        db,
        actor=agent,
        action="personal.suggestion.proposed",
        entity_type="personal_suggestion",
        entity_id=sid,
        summary=snap["title"],
        summary_el=snap["title_el"],
        details={"kind": snap["kind"], "yearly_saving_cents": snap["yearly_saving_cents"]},
    )
    audit.record(
        db,
        actor="user",
        action="personal.suggestion.approved",
        entity_type="personal_suggestion",
        entity_id=sid,
        summary=en,
        summary_el=el,
        details={"kind": snap["kind"]},
    )
    _save(row, state)
    db.commit()
    metrics.SUGGESTION_RESPONSES.labels("suggestion", "approved").inc()
    return snap


@router.post("/suggestions/{sid}/dismiss")
def dismiss(sid: str, db: DbDep) -> dict:
    row, state = _load(db)
    try:
        snap = engine.dismiss(_sc(), state, sid)
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="user",
        action="personal.suggestion.dismissed",
        entity_type="personal_suggestion",
        entity_id=sid,
        summary=f"Dismissed: {snap['title']}",
        summary_el=f"Απορρίφθηκε: {snap['title_el']}",
        details={"kind": snap["kind"]},
    )
    _save(row, state)
    db.commit()
    metrics.SUGGESTION_RESPONSES.labels("suggestion", "dismissed").inc()
    return snap


# ---- Goals ----------------------------------------------------------------------------
def _goal_out(state: dict, goal_id: int) -> dict:
    sc = _sc()
    return next(g for g in engine.goals(sc, state) if g["id"] == goal_id)


@router.post("/goals", status_code=201)
def create_goal(body: GoalIn, db: DbDep) -> dict:
    row, state = _load(db)
    try:
        g = engine.create_goal(_sc(), state, body.name, body.target_cents, body.target_date)
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="user",
        action="personal.goal.created",
        entity_type="personal_goal",
        entity_id=str(g["id"]),
        summary=f"New goal: {g['name']}, {eur(g['target_cents'])} by "
        f"{day(body.target_date)} {body.target_date.year}",
        summary_el=f"Νέος στόχος: {g['name']}, {eur(g['target_cents'], 'el')} έως "
        f"{day(body.target_date, 'el')} {body.target_date.year}",
        details={"target_cents": g["target_cents"], "target_date": g["target_date"]},
    )
    _save(row, state)
    db.commit()
    return _goal_out(state, g["id"])


@router.post("/goals/{goal_id}/contribute")
def contribute(goal_id: int, body: ContributeIn, db: DbDep) -> dict:
    row, state = _load(db)
    try:
        g = engine.contribute(_sc(), state, goal_id, body.amount_cents)
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="user",
        action="personal.goal.contributed",
        entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Moved {eur(body.amount_cents)} to savings for {g['name']}",
        summary_el=f"Μεταφορά {eur(body.amount_cents, 'el')} στις αποταμιεύσεις για τον στόχο "
        f"«{g['name']}»",
        details={"amount_cents": body.amount_cents, "saved_cents": g["saved_cents"]},
    )
    _save(row, state)
    db.commit()
    return _goal_out(state, goal_id)


@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: int, db: DbDep) -> dict:
    row, state = _load(db)
    try:
        g = engine.delete_goal(state, goal_id)
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="user",
        action="personal.goal.deleted",
        entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Deleted goal {g['name']} ({eur(g['saved_cents'])} stays in savings)",
        summary_el=f"Διαγραφή στόχου «{g['name']}» (τα {eur(g['saved_cents'], 'el')} μένουν "
        f"στις αποταμιεύσεις)",
        details={"saved_cents": g["saved_cents"]},
    )
    _save(row, state)
    db.commit()
    return {"ok": True}


# ---- Investing ------------------------------------------------------------------------
RISK_EL = {"cautious": "συντηρητικό", "balanced": "ισορροπημένο", "growth": "αναπτυξιακό"}


@router.put("/invest/profile")
def set_profile(body: ProfileIn, db: DbDep) -> dict:
    row, state = _load(db)
    state["profile"] = body.model_dump()
    audit.record(
        db,
        actor="user",
        action="personal.invest.profile",
        entity_type="personal_invest",
        entity_id="profile",
        summary=f"Investor profile: {body.risk}, {body.horizon_years} years, "
        f"{eur(body.monthly_cents)} a month",
        summary_el=f"Επενδυτικό προφίλ: {RISK_EL[body.risk]}, {body.horizon_years} χρόνια, "
        f"{eur(body.monthly_cents, 'el')} τον μήνα",
        details=body.model_dump(),
    )
    _save(row, state)
    db.commit()
    return engine.invest(_sc(), state)


@router.post("/invest/orders")
def place_order(body: OrderIn, db: DbDep) -> dict:
    row, state = _load(db)
    try:
        product = engine.place_order(_sc(), state, body.product_id, body.amount_cents)
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="invest_agent",
        action="personal.invest.order_prepared",
        entity_type="personal_invest",
        entity_id=body.product_id,
        summary=f"Prepared an order: {eur(body.amount_cents)} into {product['name']}",
        summary_el=f"Ετοιμάστηκε εντολή: {eur(body.amount_cents, 'el')} σε {product['name_el']}",
        details={"amount_cents": body.amount_cents},
    )
    audit.record(
        db,
        actor="user",
        action="personal.invest.order_placed",
        entity_type="personal_invest",
        entity_id=body.product_id,
        summary=f"Invested {eur(body.amount_cents)} in {product['name']}",
        summary_el=f"Επένδυση {eur(body.amount_cents, 'el')} σε {product['name_el']}",
        details={"amount_cents": body.amount_cents, "provider": product["provider"]},
    )
    _save(row, state)
    db.commit()
    return engine.invest(_sc(), state)


# ---- B1 standing orders and B2 household bills (Bank of Cyprus) -----------------------
FREQ_EN = {"WEEKLY": "a week", "MONTHLY": "a month", "QUARTERLY": "a quarter"}
FREQ_EL = {"WEEKLY": "την εβδομάδα", "MONTHLY": "τον μήνα", "QUARTERLY": "το τρίμηνο"}


def _bank(db: Session) -> tuple[BankClient, str, str]:
    """(bank client, subscription id, source) for money the owner moves from the personal side.
    An uploaded statement can't move money."""
    conn = active_connection(db, "personal")
    source = sources.source_for(db, "personal")
    if source == "import":
        raise PersonalError(
            409, "Connect Bank of Cyprus to do this: an uploaded statement can't move money"
        )
    return factory._bank_for(source), conn.subscription_id, source


async def _funds(
    db: Session, state: dict, cents: int, what: str, what_el: str
) -> tuple[BankClient, str, str, dict]:
    """B3 for the personal side: the current account in the app, and the bank's own funds check
    on the live sandbox account."""
    bank, sub, source = _bank(db)
    have = engine.balances(state, _sc())["cur"]
    if cents > have:
        raise funds.FundsError(
            f"Not sent: your current account can't cover {what} of {eur(cents)} "
            f"(available: {eur(have)}).",
            f"Δεν στάλθηκε: ο τρεχούμενος λογαριασμός σας δεν καλύπτει {what_el} των "
            f"{eur(cents, 'el')} (διαθέσιμα: {eur(have, 'el')}).",
            {"amount_cents": cents, "available_cents": have, "source": "balance"},
        )
    check: dict = {"amount_cents": cents, "available_cents": have, "source": "balance"}
    if source != "demo":
        accounts = await bank.list_accounts(sub)
        current = next((a for a in accounts if a.type.upper() == "CURRENT"), None)
        if current is not None:
            pay = [funds.Payment(cents, _today())]
            check = await funds.guard(bank, sub, current.account_id, pay, None, what, what_el)
            check["account_id"] = current.account_id
    return bank, sub, source, check


async def _current_account(bank: BankClient, sub: str) -> str | None:
    accounts = await bank.list_accounts(sub)
    current = next((a for a in accounts if a.type.upper() == "CURRENT"), None)
    return current.account_id if current else None


@router.post("/goals/{goal_id}/standing-order")
async def standing_order(goal_id: int, body: StandingOrderIn, db: DbDep) -> dict:
    """B1: "Put €X a month towards <goal>". After the tap, a Bank of Cyprus standing order from
    the current account to savings (sandbox: POST /v1/payments/standingOrder/initiate)."""
    locks.hold(db, "personal-money")
    row, state = _load(db)
    sc = _sc()
    try:
        g = engine.find_goal(state, goal_id)
        if g.get("standing_order"):
            raise PersonalError(409, "This goal already has a standing order")
        plan = engine.standing_order_plan(sc, g, body.amount_cents)
        bank, sub, source, check = await _funds(
            db, state, body.amount_cents, "the first transfer", "την πρώτη μεταφορά"
        )
        # Unique per request: the sandbox refuses a repeated reference (409),
        # and DEMO_TODAY makes a date-based one repeat across rehearsals.
        ref = f"PYXISGOAL{goal_id}-{int(time.time()) % 10**8}"
        result = await metrics.track_payment(
            "standing_order",
            bank.create_standing_order(
                StandingOrderRequest(
                    creditor_name=f"Savings: {g['name']}"[:35],
                    amount_cents=body.amount_cents,
                    frequency=body.frequency,
                    start_date=date.fromisoformat(plan["start_date"]),
                    last_date=date.fromisoformat(plan["last_date"]),
                    description=f"Pyxis goal: {g['name']}"[:70],
                    reference=ref,
                ),
                sub,
            ),
        )
    except PersonalError as e:
        raise _http(e) from e
    except UnsupportedOperation as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except BankApiError as e:
        raise _bank_error(e) from e
    g["standing_order"] = {
        "amount_cents": body.amount_cents,
        "frequency": body.frequency,
        "start_date": plan["start_date"],
        "last_date": plan["last_date"],
        "reference": result.reference,
        "order_id": result.order_id,
        "bank_status": result.raw_status,
        "authorization_needed": result.authorization_needed,
        "source": "boc" if source != "demo" else "demo",
        "created_on": sc.today.isoformat(),
    }
    every, every_el = FREQ_EN[body.frequency], FREQ_EL[body.frequency]
    audit.record(
        db,
        actor="savings_agent",
        action="personal.standing_order.proposed",
        entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Proposed: put {eur(body.amount_cents)} {every} towards {g['name']}",
        summary_el=f"Πρόταση: {eur(body.amount_cents, 'el')} {every_el} για τον στόχο "
        f"«{g['name']}»",
        details={"amount_cents": body.amount_cents, "frequency": body.frequency},
    )
    audit.record(
        db,
        actor="user",
        action="personal.standing_order.created",
        entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Standing order: {eur(body.amount_cents)} {every} to savings for {g['name']}, "
        f"from {day(date.fromisoformat(plan['start_date']))}",
        summary_el=f"Πάγια εντολή: {eur(body.amount_cents, 'el')} {every_el} στις αποταμιεύσεις "
        f"για «{g['name']}», από {day(date.fromisoformat(plan['start_date']), 'el')}",
        details={**g["standing_order"], "funds_check": check},
    )
    _save(row, state)
    db.commit()
    return _goal_out(state, goal_id)


@router.get("/bills")
def household_bills(db: DbDep) -> list[dict]:
    """B2: electricity, phone and broadband bills due in the next 30 days."""
    _, state = _load(db)
    db.commit()
    return engine.household_bills(_sc(), state)


@router.post("/bills/{bill_id}/pay")
async def pay_household_bill(bill_id: str, db: DbDep) -> dict:
    """B2: pay this bill with Bank of Cyprus on its due date (biller code + bill number)."""
    locks.hold(db, "personal-money")  # a double tap waits, then sees "already paid"
    row, state = _load(db)
    sc = _sc()
    try:
        bill = engine.find_bill(sc, state, bill_id)
        bank, sub, source, check = await _funds(
            db, state, bill["amount_cents"], "this bill", "αυτόν τον λογαριασμό"
        )
        result = await metrics.track_payment(
            "bill",
            bank.pay_utility_bill(
                PaymentRequest(
                    debtor_account_id=await _current_account(bank, sub),
                    creditor_name=bill["biller_name"],
                    creditor_account_id=bill["bill_number"],
                    company_code=bill["biller_code"],
                    amount_cents=bill["amount_cents"],
                    reference=f"Bill {bill['bill_number']}",
                    execution_date=date.fromisoformat(bill["due_date"]),
                    end_to_end_id=bill_id[:35],
                ),
                sub,
            ),
        )
    except PersonalError as e:
        raise _http(e) from e
    except UnsupportedOperation as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except BankApiError as e:
        raise _bank_error(e) from e
    if result.status == PaymentStatus.REJECTED:
        raise HTTPException(status_code=502, detail="Bank of Cyprus rejected the bill payment")
    payment = {
        "paid_on": sc.today.isoformat(),
        "execution_date": bill["due_date"],
        "batch_id": result.batch_id,
        "bank_status": result.raw_status,
        "bank_payment_ids": result.payment_ids,
        "source": "boc" if source != "demo" else "demo",
    }
    state.setdefault("bill_payments", {})[bill_id] = payment
    due = date.fromisoformat(bill["due_date"])
    audit.record(
        db,
        actor="bills_agent",
        action="personal.bill.proposed",
        entity_type="personal_bill",
        entity_id=bill_id,
        summary=f"Proposed: pay {bill['biller_name']} {eur(bill['amount_cents'])} on {day(due)}",
        summary_el=f"Πρόταση: πληρωμή {bill['label_el']} {eur(bill['amount_cents'], 'el')} "
        f"στις {day(due, 'el')}",
        details={"amount_cents": bill["amount_cents"], "biller_code": bill["biller_code"]},
    )
    audit.record(
        db,
        actor="user",
        action="personal.bill.paid",
        entity_type="personal_bill",
        entity_id=bill_id,
        summary=f"Paid {bill['biller_name']} bill {bill['bill_number']} "
        f"({eur(bill['amount_cents'])}) with Bank of Cyprus, on {day(due)}",
        summary_el=f"Πληρωμή λογαριασμού {bill['label_el']} {bill['bill_number']} "
        f"({eur(bill['amount_cents'], 'el')}) μέσω Τράπεζας Κύπρου, στις {day(due, 'el')}",
        details={**payment, "amount_cents": bill["amount_cents"], "funds_check": check},
    )
    _save(row, state)
    db.commit()
    return next(b for b in engine.household_bills(sc, state) if b["bill_id"] == bill_id)


# ---- Picked for you (Jinius Marketplace) and spending tips ----------------------------
def _ordered(db: Session) -> set[str]:
    """Listings with an order on its way (not picked again)."""
    from app.opportunities import marketplace

    return {
        o.data.get("listing", {}).get("id")
        for o in marketplace.orders(db)
        if o.status != "cancelled"
    }


def _picks(db: Session, state: dict) -> dict:
    from app.personal import interests

    have = engine.balances(state, _sc())["cur"]
    return interests.picks(_sc(), state, have, _ordered(db))


def _offers(db: Session) -> dict:
    from app.routers import offers as offers_router

    provider = factory.get_offers_provider()
    return offers_router.savings_for(db, provider, "personal", offers_router.read_state(db))


@router.get("/picks")
def picks(db: DbDep, limit: Annotated[int, Query(ge=1, le=60)] = 24) -> dict:
    """Jinius Marketplace picks from what the person already does (read only)."""
    _, state = _load(db)
    out = _picks(db, state)
    db.commit()
    return out | {"items": out["items"][:limit]}


@router.get("/tips")
def spending_tips(db: DbDep) -> list[dict]:
    """One decision card per spending category, open ones first."""
    from app.personal import tips

    _, state = _load(db)
    out = tips.tips(_sc(), state, _offers(db), _picks(db, state))
    db.commit()
    return out


@router.post("/tips/{tid}/approve")
def approve_tip(tid: str, db: DbDep) -> dict:
    from app.personal import tips

    row, state = _load(db)
    try:
        snap, en, el, details = tips.approve(_sc(), state, tid, _offers(db), _picks(db, state))
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="spending_agent",
        action="personal.tip.proposed",
        entity_type="personal_tip",
        entity_id=tid,
        summary=snap["title"],
        summary_el=snap["title_el"],
        details={"category": snap["category"], "figure_cents": snap["figure_cents"]},
    )
    audit.record(
        db,
        actor="user",
        action="personal.tip.approved",
        entity_type="personal_tip",
        entity_id=tid,
        summary=en,
        summary_el=el,
        details=details,
    )
    _save(row, state)
    db.commit()
    metrics.SUGGESTION_RESPONSES.labels("tip", "approved").inc()
    return snap


@router.post("/tips/{tid}/dismiss")
def dismiss_tip(tid: str, db: DbDep) -> dict:
    from app.personal import tips

    row, state = _load(db)
    try:
        snap = tips.dismiss(_sc(), state, tid, _offers(db), _picks(db, state))
    except PersonalError as e:
        raise _http(e) from e
    audit.record(
        db,
        actor="user",
        action="personal.tip.dismissed",
        entity_type="personal_tip",
        entity_id=tid,
        summary=f"Not now: {snap['title']}",
        summary_el=f"Όχι τώρα: {snap['title_el']}",
        details={"category": snap["category"]},
    )
    _save(row, state)
    db.commit()
    metrics.SUGGESTION_RESPONSES.labels("tip", "dismissed").inc()
    return snap
