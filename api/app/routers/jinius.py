"""Jinius network features: supplier invitations (J2), Tenders (J3), the Marketplace shop (J4) and
the "Through Jinius" activity panel (J5).

The Jinius Integrations API has no endpoint for these, so they run against the mock gateway
(integrations/jinius/mock.py), also with a real Jinius connection (JINIUS_MOCK_FEATURES; a feature
left out of that list answers 503). Every write is
the owner's tap on a proposal and is audited. None of it changes the forecast or the cash plan,
and none of it is part of /agents/run.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.integrations.factory import get_jinius_client
from app.integrations.jinius.base import JiniusClient, JiniusUnavailable
from app.jinius_hub import activity, invites, shop, tenders
from app.routers.bank import active_connection

router = APIRouter(prefix="/jinius", tags=["jinius"])

DbDep = Annotated[Session, Depends(get_db)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]


async def _run(db: Session, coro) -> Any:
    try:
        return await coro
    except JiniusUnavailable as e:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(e)) from e
    except (invites.InviteError, tenders.TenderError, shop.ShopError) as e:
        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e


# ---- J2: suppliers ------------------------------------------------------------------------------
@router.get("/suppliers")
async def suppliers(db: DbDep, jinius: JiniusDep) -> dict:
    active_connection(db)
    return await _run(db, invites.suppliers(db, jinius))


@router.post("/suppliers/{supplier_id}/invite")
async def invite(supplier_id: str, db: DbDep, jinius: JiniusDep) -> dict:
    """Send the Procurement agent's proposed invitation through Jinius."""
    active_connection(db)
    return await _run(db, invites.invite(db, jinius, supplier_id))


@router.post("/suppliers/{supplier_id}/dismiss")
async def dismiss(supplier_id: str, db: DbDep, jinius: JiniusDep) -> dict:
    active_connection(db)
    return await _run(db, invites.dismiss(db, jinius, supplier_id))


# ---- J3: tenders --------------------------------------------------------------------------------
@router.get("/tenders")
async def list_tenders(db: DbDep, jinius: JiniusDep) -> dict:
    active_connection(db)
    return await _run(db, tenders.list_out(db, jinius))


@router.post("/tenders/{tender_id}/simulate-replies")
async def simulate_replies(tender_id: str, db: DbDep, jinius: JiniusDep) -> dict:
    """Demo control: the suppliers reply now instead of in about a minute (demo data only)."""
    active_connection(db)
    if not get_settings().demo_story:
        raise HTTPException(status_code=403, detail="Only available with demo data")
    return await _run(db, tenders.simulate(db, jinius, tender_id))


class AwardIn(BaseModel):
    reply_id: str | None = Field(default=None, pattern=r"^[\w-]{1,64}$")


@router.post("/tenders/{tender_id}/award")
async def award(tender_id: str, db: DbDep, jinius: JiniusDep, body: AwardIn | None = None) -> dict:
    """Award the tender to Pyxis's recommendation (or a chosen reply). Not an order or a payment."""
    active_connection(db)
    reply_id = body.reply_id if body else None
    return await _run(db, tenders.award(db, jinius, tender_id, reply_id))


# ---- J4: marketplace shop -----------------------------------------------------------------------
@router.get("/shop")
async def get_shop(db: DbDep, jinius: JiniusDep) -> dict:
    active_connection(db)
    return await _run(db, shop.get(db, jinius))


@router.post("/shop")
async def create_shop(db: DbDep, jinius: JiniusDep) -> dict:
    """Create the Marketplace shop draft with the bakery's products (Jinius reviews it)."""
    active_connection(db)
    return await _run(db, shop.create(db, jinius))


# ---- J5: activity -------------------------------------------------------------------------------
@router.get("/activity")
async def get_activity(db: DbDep, jinius: JiniusDep) -> dict:
    active_connection(db)
    return await _run(db, activity.activity(db, jinius, get_settings().today()))
