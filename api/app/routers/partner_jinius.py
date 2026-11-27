"""Partner API for Jinius: the opportunities queue and marketplace orders (docs/partner-api.md).

Auth is `X-Partner-Key` with the Jinius key (app/partner/auth.py): no key or an unknown key is a
401, the Bank of Cyprus key is a 403. The key sees only Jinius's rows of the partner queue, and
every request is audited as `partner:jinius`. Submissions hold only what the owner consented to.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.opportunities import marketplace
from app.opportunities import service as opps
from app.opportunities.service import OpportunityError
from app.partner import PartnerContext, partner_router, require_partner

router = partner_router("jinius")  # /partner/v1/jinius, "Partner API" tag, key auth on every route

DbDep = Annotated[Session, Depends(get_db)]
JiniusKey = Annotated[PartnerContext, Depends(require_partner("jinius"))]


def _err(db: Session, e: OpportunityError) -> JSONResponse:
    db.rollback()
    return JSONResponse({"detail": e.detail}, status_code=e.status_code)


@router.get("/opportunities")
def list_opportunities(
    ctx: JiniusKey,
    db: DbDep,
    status: Annotated[
        Literal["submitted", "in_review", "approved", "needs_info", "declined"] | None, Query()
    ] = None,
) -> dict:
    """The opportunities businesses sent with consent, newest first."""
    opps.auto_assess(db)
    items = [opps.partner_summary(i) for i in reversed(opps.partner_items(db))]
    if status:
        items = [i for i in items if i["status"] == status]
    return {"items": items, "count": len(items)}


@router.get("/opportunities/{item_id}")
def get_opportunity(item_id: int, ctx: JiniusKey, db: DbDep) -> Any:
    """One submission: the order, the buyer, the business's verified data, forecast and risk.
    Opening it puts it in review (the demo auto-assessment then leaves it to the person)."""
    opps.auto_assess(db)
    item = opps.find_item(db, item_id)
    opps.open_in_portal(db, item)
    db.commit()
    return opps.partner_detail(item)


class Terms(BaseModel):
    payment_days: int | None = Field(default=None, ge=0, le=120)
    credit_limit_cents: int | None = Field(default=None, ge=0, le=100_000_000)
    fee_pct: float | None = Field(default=None, ge=0, le=20)
    notes: str | None = Field(default=None, max_length=300)


class AssessmentIn(BaseModel):
    decision: Literal["approved", "needs_info", "declined"]
    terms: Terms | None = None
    reason: str = Field(default="", max_length=500)


@router.post("/opportunities/{item_id}/assessment")
def assess(item_id: int, body: AssessmentIn, ctx: JiniusKey, db: DbDep) -> Any:
    """Jinius's answer: approved (with terms), needs_info or declined. Goes back to the owner."""
    item = opps.find_item(db, item_id)
    try:
        terms = body.terms.model_dump(exclude_none=True) if body.terms else {}
        opps.assess_item(db, item, body.decision, terms, body.reason.strip(), "portal")
        db.commit()
        return opps.partner_detail(item)
    except OpportunityError as e:
        return _err(db, e)


@router.get("/orders")
def list_orders(
    ctx: JiniusKey,
    db: DbDep,
    status: Annotated[
        Literal["placed", "confirmed", "shipped", "delivered", "cancelled"] | None, Query()
    ] = None,
) -> dict:
    """Marketplace orders personal customers placed through Pyxis, newest first."""
    items = [marketplace.order_out(i) for i in marketplace.orders(db)]
    if status:
        items = [i for i in items if i["status"] == status]
    return {"items": items, "count": len(items)}


class OrderStatusIn(BaseModel):
    status: Literal["confirmed", "shipped", "delivered", "cancelled"]
    note: str = Field(default="", max_length=300)


@router.post("/orders/{item_id}/status")
def order_status(item_id: int, body: OrderStatusIn, ctx: JiniusKey, db: DbDep) -> Any:
    """The merchant moves an order on: placed -> confirmed -> shipped -> delivered, or cancelled."""
    item = marketplace.find_order(db, item_id)
    try:
        marketplace.update_status(db, item, body.status, body.note.strip())
        return marketplace.order_out(item)
    except OpportunityError as e:
        return _err(db, e)
