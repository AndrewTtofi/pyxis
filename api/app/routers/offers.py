"""Offers and cost cuts: search supplier offers, compare same-quality alternatives to what the
business (or the owner) buys today, and request a quote through Jinius Tenders.

Prices come from the offers provider (demo catalogue in MOCK_MODE, the Jinius marketplace once
its API is shared). Decisions live in the single `offers_state` row. Switching is a quote
request, never an order or a payment, so it does not change the 90-day forecast; savings are
yearly figures. Every decision is audited. Contract: docs/offers-api.md.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit
from app.config import get_settings
from app.db import get_db
from app.integrations.factory import get_jinius_client, get_offers_provider
from app.integrations.jinius.base import JiniusClient
from app.integrations.offers.base import OffersProvider
from app.jinius_hub import tenders
from app.models import OffersState, PersonalState
from app.offers import engine
from app.routers.bank import active_connection
from app.routers.personal import STATE_ID as PERSONAL_STATE_ID

router = APIRouter(prefix="/offers", tags=["offers"])

DbDep = Annotated[Session, Depends(get_db)]
OffersDep = Annotated[OffersProvider, Depends(get_offers_provider)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
STATE_ID = 1
MAX_PRICE_CENTS = 100_000_000
Side = Literal["business", "personal"]


def _load(db: Session) -> tuple[OffersState, dict[str, Any]]:
    """The connection check, then the state row (created on first use)."""
    active_connection(db)
    row = db.get(OffersState, STATE_ID)
    if row is None:
        # Two first requests can race: create inside a savepoint, fall back to the other's row.
        try:
            with db.begin_nested():
                db.add(OffersState(id=STATE_ID, data=engine.default_state()))
        except IntegrityError:
            pass
        row = db.get(OffersState, STATE_ID, populate_existing=True)
        assert row is not None
    return row, engine.normalise_state(row.data)


def read_state(db: Session) -> dict[str, Any]:
    """The decisions without creating the row (for read-only callers like the assistant)."""
    row = db.get(OffersState, STATE_ID)
    return engine.normalise_state(row.data if row else None)


def personal_state(db: Session) -> dict | None:
    row = db.get(PersonalState, PERSONAL_STATE_ID)
    return row.data if row else None


def savings_for(db: Session, provider: OffersProvider, workspace: str, state: dict) -> dict:
    return engine.savings(provider, workspace, get_settings().today(), state, personal_state(db))


def _find(db: Session, provider: OffersProvider, state: dict, item_id: str) -> dict:
    for ws in ("business", "personal"):
        for item in savings_for(db, provider, ws, state)["items"]:
            if item["id"] == item_id:
                return item
    raise HTTPException(status_code=404, detail="No such saving")


@router.get("/search")
def search(
    db: DbDep,
    provider: OffersDep,
    q: Annotated[str, Query(min_length=1, max_length=120)],
    workspace: Annotated[Side | None, Query()] = None,
    max_cents: Annotated[int | None, Query(ge=1, le=MAX_PRICE_CENTS)] = None,
    lang: Annotated[Literal["en", "el"], Query()] = "en",
) -> dict:
    active_connection(db)
    return engine.search(provider, q.strip(), workspace, max_cents)


@router.get("/savings")
def savings(db: DbDep, provider: OffersDep, workspace: Side = "business") -> dict:
    _, state = _load(db)
    db.commit()
    return savings_for(db, provider, workspace, state)


def _decide(db: Session, provider: OffersProvider, item_id: str, status: str) -> dict:
    row, state = _load(db)
    item = _find(db, provider, state, item_id)
    if item["status"] != "open":
        raise HTTPException(status_code=409, detail=f"Already {item['status']}")
    cand, cur = item["candidate"], item["current"]
    state["decided"][item_id] = {"status": status, "candidate_id": cand["id"]}
    details = {
        "category": item["category"],
        "from_supplier": cur["supplier"],
        "to_supplier": cand["supplier"],
        "from_unit_price_cents": cur["unit_price_cents"],
        "to_unit_price_cents": cand["unit_price_cents"],
        "saving_year_cents": item["saving_year_cents"],
    }
    if status == "switched":
        en, el = engine.audit_summary(item)
        audit.record(
            db,
            actor="user",
            action="offers.switch",
            entity_type="offers_saving",
            entity_id=item_id,
            summary=en,
            summary_el=el,
            details=details | {"channel": engine.CHANNEL},
        )
        msg, msg_el = engine.quote_message(item)
    else:
        audit.record(
            db,
            actor="user",
            action="offers.dismiss",
            entity_type="offers_saving",
            entity_id=item_id,
            summary=f"Dismissed: {item['title']}",
            summary_el=f"Απορρίφθηκε: {item['title_el']}",
            details=details,
        )
        msg = f"Kept {cur['supplier']} for {item['label']}."
        msg_el = f"Μένετε με την {cur['supplier']} για {item['label_el']}."
    row.data = state
    flag_modified(row, "data")
    db.commit()
    return item | {"status": status, "message": msg, "message_el": msg_el}


@router.post("/savings/{item_id}/switch")
async def switch(item_id: str, db: DbDep, provider: OffersDep, jinius: JiniusDep) -> dict:
    """Request a quote from the cheaper supplier through Jinius Tenders (not an order). A business
    request also opens a Jinius tender (J3, app/jinius_hub/tenders.py)."""
    out = _decide(db, provider, item_id, "switched")
    tender = await tenders.open_for_switch(db, jinius, provider, out)
    return out | {"tender_id": tender.tender_id if tender else None}


@router.post("/savings/{item_id}/dismiss")
def dismiss(item_id: str, db: DbDep, provider: OffersDep) -> dict:
    return _decide(db, provider, item_id, "dismissed")
