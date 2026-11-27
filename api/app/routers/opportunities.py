"""Jinius sales opportunities (business) and Jinius Marketplace purchases (personal), customer side.

docs/smart-loans-and-partner-apis.md §2. The owner always sees an opportunity first; it goes to
Jinius only after the consent tap, and the forecast changes only when the owner confirms an
opportunity Jinius approved. Every write is audited. The partner side is routers/partner_jinius.py.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.opportunities import marketplace
from app.opportunities import service as opps
from app.opportunities.service import OpportunityError
from app.partner import webhooks
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/opportunities", tags=["opportunities"])
market = APIRouter(prefix="/marketplace", tags=["marketplace"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
OPP_ID = r"^[\w-]{1,64}$"


def _err(db: Session, e: OpportunityError) -> JSONResponse:
    db.rollback()
    return JSONResponse({"detail": e.detail, "detail_el": e.detail_el}, status_code=e.status_code)


async def _run(db: Session, coro) -> Any:
    try:
        return await coro
    except OpportunityError as e:
        return _err(db, e)
    except BankApiError as e:
        db.rollback()
        raise _bank_error(e) from e


@router.get("")
async def list_opportunities(db: DbDep, bank: BankDep, jinius: JiniusDep) -> Any:
    """Open opportunities first, with margin, cash effect, capacity, risk and financing need."""
    return await _run(db, opps.list_out(db, bank, jinius))


@router.get("/{opp_id}")
async def get_opportunity(opp_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep) -> Any:
    return await _run(db, opps.get_out(db, bank, jinius, opp_id))


class AcceptIn(BaseModel):
    consent: bool = False


@router.post("/{opp_id}/accept")
async def accept(
    opp_id: str, body: AcceptIn, tasks: BackgroundTasks, db: DbDep, bank: BankDep, jinius: JiniusDep
) -> Any:
    """The consent tap: send the opportunity and the listed data to Jinius for a fast assessment."""
    try:
        out, item = await opps.accept(db, bank, jinius, opp_id, body.consent)
    except OpportunityError as e:
        return _err(db, e)
    except BankApiError as e:
        db.rollback()
        raise _bank_error(e) from e
    webhooks.schedule(tasks, "jinius", "opportunity.submitted", opps.partner_summary(item))
    return out | {
        "message": f"Sent to Jinius ({item.ref}). You'll see its answer here.",
        "message_el": f"Στάλθηκε στο Jinius ({item.ref}). Θα δείτε την απάντηση εδώ.",
    }


@router.post("/{opp_id}/dismiss")
async def dismiss(opp_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep) -> Any:
    return await _run(db, opps.dismiss(db, bank, jinius, opp_id))


@router.post("/{opp_id}/confirm")
async def confirm(opp_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep) -> Any:
    """Take an order Jinius approved: its cash flows are added to the forecast (audited)."""
    return await _run(db, opps.confirm(db, bank, jinius, opp_id))


# ---- Jinius Marketplace (personal purchases) --------------------------------------------
@market.get("/search")
def search(
    db: DbDep,
    q: Annotated[str, Query(min_length=1, max_length=120)],
    workspace: Annotated[Literal["personal", "business"], Query()] = "personal",
    max_cents: Annotated[int | None, Query(ge=1, le=100_000_000)] = None,
) -> dict:
    active_connection(db, workspace)
    out = marketplace.search(q.strip(), max_cents)
    balance = marketplace.personal_balance(db) if workspace == "personal" else None
    for x in out["items"]:
        x["cash_ok"] = None if balance is None else x["total_cents"] <= balance
    return out | {"workspace": workspace, "balance_cents": balance}


class OrderIn(BaseModel):
    listing_id: str = Field(pattern=OPP_ID)
    pay_with: Literal["cash", "loan"]
    application_id: str | None = Field(default=None, max_length=64)


@market.post("/orders")
def place_order(body: OrderIn, tasks: BackgroundTasks, db: DbDep) -> Any:
    """Order from the merchant on Jinius: cash from the personal account, or a BoC smart loan."""
    try:
        item = marketplace.place(db, body.listing_id, body.pay_with, body.application_id)
    except OpportunityError as e:
        return _err(db, e)
    except HTTPException:
        db.rollback()
        raise
    out = marketplace.order_out(item)
    webhooks.schedule(tasks, "jinius", "order.placed", out)
    return out | {
        "message": f"Order {item.ref} placed with {out['listing']['merchant']} on Jinius.",
        "message_el": f"Η παραγγελία {item.ref} στάλθηκε στο {out['listing']['merchant']} "
        "μέσω Jinius.",
    }


@market.get("/orders")
def list_orders(db: DbDep) -> dict:
    active_connection(db, "personal")
    return {"items": [marketplace.order_out(i) for i in marketplace.orders(db)]}
