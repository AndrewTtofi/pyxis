"""Big goals (app/personal/big_goals.py): templates, a home or car goal with its saving plan, and
readiness for a Bank of Cyprus mortgage or car-loan pre-approval. Every write is audited; the
standing order and the pre-approval reuse the existing endpoints
(`POST /personal/goals/{id}/standing-order`, `POST /loans/quote` + `/loans/applications`)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit, b2c_plans
from app.agents.text import eur
from app.db import get_db
from app.loans import service as loans
from app.partner import store
from app.personal import big_goals as B
from app.personal import engine
from app.personal.engine import PersonalError
from app.routers.personal import _load, _save, _sc, _today

router = APIRouter(prefix="/personal/goals", tags=["personal"])
DbDep = Annotated[Session, Depends(get_db)]


def _err(db: Session, e: PersonalError) -> JSONResponse:
    db.rollback()
    return JSONResponse({"detail": e.detail}, status_code=e.status)


def capacity(sc, state: dict, exclude: int | None = None) -> int:
    """What the household usually keeps a month, minus what earlier goals already need."""
    m = engine.metrics(sc, state)
    cap = max(0, int(m["avg_saved"]))
    for g in engine.goals(sc, state, m):
        if g["id"] != exclude and g["saved_cents"] < g["target_cents"]:
            so = g.get("standing_order") or {}
            cap -= int(so.get("amount_cents") or (g.get("big") or {}).get("monthly_cents")
                       or g["monthly_needed_cents"])  # fmt: skip
    return max(0, cap)


def idle(sc, state: dict) -> int:
    """Cash sitting unused in the current account (after the next 30 days): a head start."""
    return max(0, int(engine.metrics(sc, state)["idle"]))


def _applications(db: Session) -> list[dict]:
    items = store.list_items(db, loans.PARTNER, loans.KIND, workspace="personal")
    return [{"id": i.id, "ref": i.ref, "status": i.status, "goal_id": i.data.get("goal_id"),
             "kind": i.data.get("kind"), "decision": i.decision or None,
             "status_en": loans.status_words(i)[0], "status_el": loans.status_words(i)[1]}
            for i in items if i.data.get("goal_id")]  # fmt: skip


def big_list(db: Session) -> dict:
    loans.settle_due(db)
    _, state = _load(db)
    sc = _sc()
    pf = loans.personal_facts(db)
    rent = loans.rent_cents(db)
    apps = _applications(db)
    out = []
    for g in engine.goals(sc, state):
        if g.get("big"):
            out.append(g | {"readiness": B.readiness(g, pf, rent, sc.today, apps)})
    tpls = B.templates(capacity(sc, state), sc.today, idle(sc, state))
    return {"goals": out, "today": sc.today, **tpls}


@router.get("/templates")
def templates(db: DbDep) -> dict:
    """Home and car (with an example plan from this household's numbers) plus simple goals."""
    _, state = _load(db)
    sc = _sc()
    out = B.templates(capacity(sc, state), sc.today, idle(sc, state))
    db.commit()
    return out


@router.get("/big")
def list_big(db: DbDep) -> dict:
    out = big_list(db)
    db.commit()
    return out


class BigIn(BaseModel):
    template: str = Field(pattern=r"^(home|car)$")
    price_cents: int = Field(ge=100_000, le=500_000_000)  # €1,000 to €5m
    place: str = Field(default="", max_length=40)
    monthly_cents: int | None = Field(default=None, ge=1_000, le=1_000_000)
    # Head start moved now from the current account to the goal (opt-in; the UI suggests idle cash).
    start_cents: int = Field(default=0, ge=0, le=500_000_000)


@router.post("/big", status_code=201)
def create_big(body: BigIn, db: DbDep):
    row, state = _load(db)
    sc = _sc()
    place = " ".join(body.place.split())
    try:
        g = B.create(state, sc.today, body.template, body.price_cents, place,
                     capacity(sc, state), body.monthly_cents, body.start_cents)  # fmt: skip
        start = int(g["big"]["start_cents"])
        if start:
            engine.contribute(sc, state, g["id"], start)
    except PersonalError as e:
        return _err(db, e)
    big = g["big"]
    audit.record(
        db, actor="user", action="personal.goal.created", entity_type="personal_goal",
        entity_id=str(g["id"]),
        summary=f"New big goal: {g['name']}, price {eur(big['price_cents'])}, deposit "
        f"{eur(g['target_cents'])}, {eur(big['monthly_cents'])} a month",
        summary_el=f"Νέος μεγάλος στόχος: {g['name_el']}, τιμή {eur(big['price_cents'], 'el')}, "
        f"προκαταβολή {eur(g['target_cents'], 'el')}, {eur(big['monthly_cents'], 'el')} τον μήνα",
        details={"big": big, "target_cents": g["target_cents"], "target_date": g["target_date"],
                 "start_cents": start},
    )  # fmt: skip
    _save(row, state)
    db.flush()
    b2c_plans.home_or_car(db, g, sc.today)  # the guided plan: target to completion
    db.commit()
    return next(x for x in big_list(db)["goals"] if x["id"] == g["id"])


@router.get("/{goal_id}/readiness")
def readiness(goal_id: int, db: DbDep):
    found = next((x for x in big_list(db)["goals"] if x["id"] == goal_id), None)
    db.commit()
    if found is None:
        return JSONResponse({"detail": "Big goal not found"}, status_code=404)
    return found["readiness"]


@router.post("/{goal_id}/check")
def check_now(goal_id: int, db: DbDep):
    """ "Check now": readiness worked out again from today's numbers (audited)."""
    found = next((x for x in big_list(db)["goals"] if x["id"] == goal_id), None)
    if found is None:
        return JSONResponse({"detail": "Big goal not found"}, status_code=404)
    r = found["readiness"]
    audit.record(
        db, actor="user", action="personal.goal.readiness_checked", entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Checked readiness for {found['name']}: {r['sentence_en']}",
        summary_el=f"Έλεγχος ετοιμότητας για {found['name_el']}: {r['sentence_el']}",
        details={"score": r["score"], "grade": r["grade"], "ready": r["ready"],
                 "today": _today().isoformat()},
    )  # fmt: skip
    db.commit()
    return r
