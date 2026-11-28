"""The path to a goal (app/personal/goal_path.py): GET the step-by-step route for any personal goal,
and the one write it adds, "free up €Y a month" (step 2).

The other steps reuse what is already there, each audited where it runs: the Bank of Cyprus
standing order (`POST /personal/goals/{id}/standing-order`), the Jinius Marketplace checkout in
instalments (`/marketplace/...`), Jinius cheaper deals (`POST /offers/savings/{id}/switch`) and the
Bank of Cyprus pre-approval (`/loans/quote` + `/loans/applications`).
"""

from __future__ import annotations

import time
from datetime import date
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import audit, locks, metrics
from app.agents.text import day, eur
from app.db import get_db
from app.integrations.bank.base import BankClient, StandingOrderRequest, UnsupportedOperation
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client, get_offers_provider
from app.integrations.jinius.base import JiniusClient
from app.integrations.offers.base import OffersProvider
from app.opportunities import marketplace
from app.personal import engine
from app.personal import goal_path as P
from app.personal.engine import PersonalError
from app.routers import big_goals as BG
from app.routers import offers as offers_router
from app.routers import opportunities as opp_router
from app.routers import personal as personal_router
from app.routers.bank import _bank_error

router = APIRouter(prefix="/personal/goals", tags=["personal"])
DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
OffersDep = Annotated[OffersProvider, Depends(get_offers_provider)]


def _listing_for(category: str, target: int) -> dict | None:
    """The cheapest well-rated listing in the category, preferring one within the goal's amount."""
    xs = [marketplace.listing_out(x) for x in marketplace.listings() if x["category"] == category]
    if not xs:
        return None
    within = [x for x in xs if x["total_cents"] <= target] or xs
    return min(within, key=lambda x: (x["total_cents"], -x["rating"], x["id"]))


def _ordered(db: Session, category: str) -> bool:
    return any(
        (o.data.get("listing") or {}).get("category") == category and o.status != "cancelled"
        for o in marketplace.orders(db)
    )


async def _jinius(
    db: Session, bank: BankClient, jinius: JiniusClient, g: dict, offers: list[dict]
) -> dict | None:
    big = g.get("big")
    if big and big["kind"] == "car":
        item = next(
            (
                o
                for o in offers
                if o.get("category") == "insurance_car" and o["status"] in ("open", "switched")
            ),
            None,
        )
        return {"mode": "deal", "item": item} if item else None
    category = P.BIG_JINIUS.get(big["kind"]) if big else marketplace.detect_category(g["name"])
    if not category:
        return None
    x = _listing_for(category, int(g["target_cents"]))
    if x is None:
        return None
    try:
        inst = await opp_router.listing_instalments(x["id"], db, bank, jinius)
    except Exception:  # noqa: BLE001 - the instalment line is a nice-to-have, never a failure
        db.rollback()
        inst = None
    return {
        "mode": "buy",
        "listing": x,
        "query": category,
        "instalments": inst,
        "ordered": _ordered(db, category),
        "for_big": bool(big),
    }


def _inputs(db: Session, provider: OffersProvider, goal_id: int) -> dict[str, Any]:
    """Everything the path needs except the async Jinius step."""
    _, state = personal_router._load(db)
    sc = personal_router._sc()
    row = next((g for g in engine.goals(sc, state) if g["id"] == goal_id), None)
    if row is None:
        raise PersonalError(404, "Goal not found")
    raw = engine.find_goal(state, goal_id)
    g = row | {"path": raw.get("path")}
    apps = BG._applications(db)
    application = next((a for a in apps if a.get("goal_id") == goal_id), None)
    left = max(0, int(g["target_cents"]) - int(g["saved_cents"]))
    if g.get("big"):
        found = next(x for x in BG.big_list(db)["goals"] if x["id"] == goal_id)
        r = found["readiness"]
        pre = r["preapproval"]
        q = urlencode(
            {
                "purpose": g["name"],
                "amount": pre["amount_cents"],
                "kind": pre["kind"],
                "goal": goal_id,
            }
        )
        loan = r["loan"] | {"href": f"/personal/loans?{q}", "application": application}
    else:
        q = urlencode({"purpose": g["name"], "amount": max(left, 10_000), "goal": goal_id})
        loan = P.personal_loan(max(left, 10_000)) | {
            "href": f"/personal/loans?{q}",
            "application": application,
        }
    offers = offers_router.savings_for(db, provider, "personal", offers_router.read_state(db))
    skip = ("insurance_car",) if (g.get("big") or {}).get("kind") == "car" else ()
    cuts = P.cuts_from(engine.suggestions(sc, state), state["decided"], offers["items"], skip)
    elsewhere = sum(P.extra_cents(x) for x in state["goals"] if x["id"] != goal_id)
    return {
        "state": state,
        "sc": sc,
        "goal": g,
        "loan": loan,
        "offers": offers["items"],
        "cuts": cuts,
        "elsewhere": elsewhere,
        "capacity": BG.capacity(sc, state, exclude=goal_id),
    }


async def build(
    db: Session, provider: OffersProvider, bank: BankClient, jinius: JiniusClient, goal_id: int
) -> dict:
    i = _inputs(db, provider, goal_id)
    j = await _jinius(db, bank, jinius, i["goal"], i["offers"])
    return P.compute(
        i["goal"],
        today=i["sc"].today,
        capacity=i["capacity"],
        cuts=i["cuts"],
        assigned_elsewhere=i["elsewhere"],
        jinius=j,
        loan=i["loan"],
    )


@router.get("/{goal_id}/path")
async def get_path(goal_id: int, db: DbDep, provider: OffersDep, bank: BankDep, jinius: JiniusDep):
    try:
        out = await build(db, provider, bank, jinius, goal_id)
    except PersonalError as e:
        db.rollback()
        return JSONResponse({"detail": e.detail}, status_code=e.status)
    db.commit()
    return out


class FreeUpIn(BaseModel):
    # Leave both out to take every open cut; pass ids to take only those.
    suggestion_ids: list[str] | None = Field(default=None, max_length=20)
    offer_ids: list[str] | None = Field(default=None, max_length=20)


@router.post("/{goal_id}/path/free-up")
async def free_up(
    goal_id: int, body: FreeUpIn, db: DbDep, provider: OffersDep, bank: BankDep, jinius: JiniusDep
):
    """Step 2 after the person's yes: take the cuts (each audited by its own endpoint: the
    suggestion approvals and the Jinius quote requests), then a second Bank of Cyprus standing order
    moves the money they free up to this goal every month."""
    try:
        i = _inputs(db, provider, goal_id)
    except PersonalError as e:
        db.rollback()
        return JSONResponse({"detail": e.detail}, status_code=e.status)
    path = P.compute(
        i["goal"],
        today=i["sc"].today,
        capacity=i["capacity"],
        cuts=i["cuts"],
        assigned_elsewhere=i["elsewhere"],
        jinius=None,
        loan=i["loan"],
    )
    if path["left_cents"] == 0:
        return JSONResponse({"detail": "This goal is already reached"}, status_code=409)
    open_cuts = [c for c in i["cuts"] if c["status"] == "open"]
    pick_s = set(body.suggestion_ids) if body.suggestion_ids is not None else None
    pick_o = set(body.offer_ids) if body.offer_ids is not None else None
    taken: list[dict] = []
    for c in open_cuts:
        chosen = pick_s if c["source"] == "pyxis" else pick_o
        if chosen is not None and c["id"] not in chosen:
            continue
        try:
            if c["source"] == "pyxis":
                personal_router.approve(c["id"], db)  # audited: savings_agent, then user
            else:
                await offers_router.switch(c["id"], db, provider, jinius)  # audited quote request
            taken.append(c)
        except HTTPException:
            db.rollback()  # already decided, or not possible now: skip it
    unassigned = max(0, path["to_free_cents"] - sum(c["monthly_cents"] for c in open_cuts))
    amount = (sum(c["monthly_cents"] for c in taken) + unassigned) // P.ROUND * P.ROUND
    amount = min(amount, path["left_cents"])
    if amount < P.MIN_ORDER_CENTS:
        db.commit()
        if not taken:
            return JSONResponse({"detail": "Nothing to free up right now"}, status_code=409)
        return await build(db, provider, bank, jinius, goal_id)

    locks.hold(db, "personal-money")
    row, state = personal_router._load(db)
    sc = personal_router._sc()
    try:
        g = engine.find_goal(state, goal_id)
        plan = engine.standing_order_plan(sc, g, amount)
        client, sub, source, check = await personal_router._funds(
            db, state, amount, "the first transfer", "την πρώτη μεταφορά"
        )
        n = len((g.get("path") or {}).get("extra_orders", [])) + 1
        result = await metrics.track_payment(
            "standing_order",
            client.create_standing_order(
                StandingOrderRequest(
                    creditor_name=f"Savings: {g['name']}"[:35],
                    amount_cents=amount,
                    frequency="MONTHLY",
                    start_date=date.fromisoformat(plan["start_date"]),
                    last_date=date.fromisoformat(plan["last_date"]),
                    description=f"Pyxis goal, freed up: {g['name']}"[:70],
                    # Unique per request (see personal.py standing_order).
                    reference=f"PYXISGOAL{goal_id}X{n}-{int(time.time()) % 10**8}",
                ),
                sub,
            ),
        )
    except PersonalError as e:
        db.rollback()
        return JSONResponse({"detail": e.detail}, status_code=e.status)
    except UnsupportedOperation as e:
        db.rollback()
        return JSONResponse({"detail": str(e)}, status_code=409)
    except BankApiError as e:
        db.rollback()
        raise _bank_error(e) from e
    order = {
        "amount_cents": amount,
        "frequency": "MONTHLY",
        "start_date": plan["start_date"],
        "last_date": plan["last_date"],
        "reference": result.reference,
        "order_id": result.order_id,
        "bank_status": result.raw_status,
        "source": "boc" if source != "demo" else "demo",
        "created_on": sc.today.isoformat(),
        "cuts": [c["id"] for c in taken],
    }
    g.setdefault("path", {}).setdefault("extra_orders", []).append(order)
    names = ", ".join(c["title"] for c in taken) or "changes you made earlier"
    names_el = ", ".join(c["title_el"] for c in taken) or "αλλαγές που κάνατε νωρίτερα"
    start = date.fromisoformat(plan["start_date"])
    audit.record(
        db,
        actor="savings_agent",
        action="personal.goal_path.free_up_proposed",
        entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Proposed: free up {eur(amount)} a month for {g['name']} ({names})",
        summary_el=f"Πρόταση: να ελευθερωθούν {eur(amount, 'el')} τον μήνα για τον στόχο "
        f"«{g.get('name_el', g['name'])}» ({names_el})",
        details={"amount_cents": amount, "cuts": [c["id"] for c in taken]},
    )
    audit.record(
        db,
        actor="user",
        action="personal.goal_path.freed_up",
        entity_type="personal_goal",
        entity_id=str(goal_id),
        summary=f"Standing order: the {eur(amount)} a month freed up goes to savings for "
        f"{g['name']}, from {day(start)}",
        summary_el=f"Πάγια εντολή: τα {eur(amount, 'el')} τον μήνα που ελευθερώθηκαν πάνε στις "
        f"αποταμιεύσεις για «{g.get('name_el', g['name'])}», από {day(start, 'el')}",
        details={**order, "funds_check": check},
    )
    personal_router._save(row, state)
    db.commit()
    return await build(db, provider, bank, jinius, goal_id)
