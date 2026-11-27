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
    pay_with: Literal["cash", "loan", "instalments"]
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


class CheckoutIn(BaseModel):
    listing_id: str = Field(pattern=OPP_ID)
    quote_id: int
    option_id: str = Field(min_length=1, max_length=40)
    consent: bool
    lang: Literal["en", "el"] = "en"


@market.post("/checkout")
async def checkout(
    body: CheckoutIn, tasks: BackgroundTasks, db: DbDep, bank: BankDep, jinius: JiniusDep
) -> Any:
    """ "Pay in 3, 6 or 12 instalments with Bank of Cyprus": one tap after the quote. The
    application goes to the Bank of Cyprus queue (instant decision on demo data), the offer is
    accepted (the instalments join the upcoming payments) and the order is placed: the merchant
    on Jinius is paid in full upfront by Bank of Cyprus. Everything is audited."""
    from app.loans import service as loans
    from app.models import LoanQuote

    if body.consent is not True:
        raise HTTPException(status_code=422, detail="Consent is required")
    x = marketplace.find_listing(body.listing_id)
    q = db.get(LoanQuote, body.quote_id)
    if x is None or q is None or q.workspace != "personal":
        raise HTTPException(status_code=404, detail="Not found")
    total = x["price_cents"] + x["delivery_fee_cents"]
    data = q.data or {}
    if data.get("kind") != "checkout" or int(data.get("amount_cents", 0)) != total:
        raise HTTPException(status_code=422, detail="This quote isn't for this item")
    item = await loans.apply(db, bank, jinius, tasks, workspace="personal", quote_id=q.id,
                             option_id=body.option_id, lang=body.lang)  # fmt: skip
    if (item.decision or {}).get("decision") not in ("preapproved", "conditional"):
        return JSONResponse({"application": loans.app_out(item), "order": None}, status_code=202)
    loans.accept(db, item, tasks)
    try:
        order = marketplace.place(db, x["id"], "instalments", item.ref)
    except OpportunityError as e:
        return _err(db, e)
    from app import b2c_plans  # the guided plan: pre-approval, order, delivery, instalments

    plan = b2c_plans.checkout(db, order, item.ref)
    db.commit()
    out = marketplace.order_out(order)
    webhooks.schedule(tasks, "jinius", "order.placed", out)
    return {
        "plan_id": plan.id,
        "application": loans.app_out(item),
        "order": out,
        "message": f"Order {order.ref} placed with {x['merchant']} on Jinius. Bank of Cyprus paid "
        f"the shop in full; you pay {out['instalments']['count']} instalments.",
        "message_el": f"Η παραγγελία {order.ref} στάλθηκε στο {x['merchant']} μέσω Jinius. Η "
        f"Τράπεζα Κύπρου πλήρωσε ολόκληρο το ποσό· εσείς πληρώνετε "
        f"{out['instalments']['count']} δόσεις.",
    }


@market.get("/listings/{listing_id}/instalments")
async def listing_instalments(listing_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep) -> Any:
    """Read only (nothing saved, nothing shared): the one-line "Pyxis suggests" on a listing,
    e.g. "Spread it over 6 months for €133 a month: you can afford it". `available` is false
    when the instalments don't fit."""
    from app.loans import service as loans

    x = marketplace.find_listing(listing_id)
    if x is None:
        raise HTTPException(status_code=404, detail="No such listing")
    active_connection(db, "personal")
    total = x["price_cents"] + x["delivery_fee_cents"]
    q = await loans.make_quote(db, bank, jinius, workspace="personal", purpose=x["title"],
                               amount_cents=total, kind="checkout", offer_id=x["id"],
                               save=False)  # fmt: skip
    # End the transaction before returning: an async handler must not hold row locks while other
    # requests run on the event loop.
    db.commit()
    co = q.checkout or {}
    best = next(o for o in q.options if o.id == q.recommended_option_id)
    return {"listing_id": x["id"], "available": bool(co.get("available")),
            "grade": co.get("grade"), "instalments": best.term_months,
            "monthly_cents": best.monthly_cents, "apr": best.apr,
            "sentence_en": co.get("sentence_en"), "sentence_el": co.get("sentence_el")}  # fmt: skip
