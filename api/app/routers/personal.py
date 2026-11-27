"""Personal finance (B2C): the owner's own accounts, savings suggestions, goals and investing.

The data is the deterministic demo person (`app/personal/scenario.py`) or, when the personal
source is `import`, the uploaded statement (`app/personal/imported.py`); what the user changes
(decisions, goals, transfers, holdings, invest profile) lives in the single `personal_state`
row. Every change is audited: the agent that proposed it, then the user's decision.
Contract: docs/personal-api.md.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit, sources
from app.agents.text import day, eur
from app.config import get_settings
from app.db import get_db
from app.models import PersonalState
from app.personal import engine
from app.personal.engine import PersonalError
from app.personal.scenario import CATEGORIES
from app.routers.bank import active_connection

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
