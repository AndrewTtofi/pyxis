"""JCC card payments: the customer's pay page, the gateway callback, and the owner's views.

Public (no Pyxis session; the customer and JCC call these):
- GET  /jcc/pay/{order_id}          what the pay page shows (merchant, invoice, amount, status)
- POST /jcc/mock/pay/{order_id}     mock gateway only: the customer pays on the test page
- POST /jcc/mock/decline/{order_id} mock gateway only: the test page's "Decline" button
- GET  /jcc/callback                JCC's payment notification (re-checked with the gateway)

Owner:
- GET  /jcc/orders                  card payments and open pay links
- GET  /jcc/counter                 the permanent counter QR (SVG) and its link
- POST /jcc/orders/{order_id}/refund
"""

from __future__ import annotations

import re
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import locks
from app.config import get_settings
from app.db import get_db
from app.integrations.factory import get_jcc_gateway
from app.integrations.jcc import service
from app.integrations.jcc.base import JccError, JccGateway
from app.integrations.jcc.mock import METHODS, MockJccGateway
from app.models import JccOrder

router = APIRouter(prefix="/jcc", tags=["jcc"])

DbDep = Annotated[Session, Depends(get_db)]
# JCC order ids are UUIDs; counter links are "counter-<12 hex>".
_ID = re.compile(
    r"^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|counter-[0-9a-f]{12})$"
)

Status = Literal["registered", "paid", "declined", "refunded", "reversed"]


GatewayDep = Annotated[JccGateway, Depends(get_jcc_gateway)]


class PayPageOut(BaseModel):
    order_id: str
    kind: Literal["invoice", "counter"]
    merchant: str
    invoice_number: str | None = None
    customer: str | None = None
    description: str
    amount_cents: int | None  # None = the payer types the amount (counter QR)
    max_amount_cents: int | None = None
    currency: str = "EUR"
    status: Status
    method: str | None = None
    paid_on: date | None = None
    language: str = "en"
    gateway: Literal["mock", "test"]
    # Test mode: JCC's own page (the customer is sent there instead)
    form_url: str | None = None


class PayIn(BaseModel):
    method: Literal["card", "apple_pay", "google_pay"] = "card"
    amount_cents: int | None = Field(default=None, gt=0, le=service.MAX_COUNTER_CENTS)
    language: Literal["en", "el"] = "en"


class OrderOut(BaseModel):
    order_id: str
    order_number: str
    kind: str
    invoice_id: str | None
    invoice_number: str | None
    customer: str
    amount_cents: int
    refunded_cents: int
    status: Status
    method: str | None
    paid_on: date | None
    form_url: str
    created_at: str


class OrdersOut(BaseModel):
    gateway: Literal["mock", "test"]
    received_cents: int
    orders: list[OrderOut]


class CounterOut(BaseModel):
    link_id: str
    url: str
    svg: str
    gateway: Literal["mock", "test"]


def _order_out(o: JccOrder) -> OrderOut:
    return OrderOut(
        order_id=o.order_id,
        order_number=o.order_number,
        kind=o.kind,
        invoice_id=o.invoice_id,
        invoice_number=o.invoice_number,
        customer=o.customer,
        amount_cents=o.amount_cents,
        refunded_cents=o.refunded_cents,
        status=o.status,  # type: ignore[arg-type]
        method=o.method,
        paid_on=o.paid_on,
        form_url=o.form_url,
        created_at=o.created_at.isoformat(),
    )


def _check_id(order_id: str) -> None:
    if not _ID.match(order_id):
        raise HTTPException(status_code=404, detail="Unknown payment")


def _jcc_error(e: JccError) -> HTTPException:
    return HTTPException(status_code=409 if e.error_code != "-1" else 502, detail=e.error_message)


def _page(db: Session, o: JccOrder, gw: JccGateway) -> PayPageOut:
    return PayPageOut(
        order_id=o.order_id,
        kind="invoice" if o.kind == "invoice" else "counter",
        merchant=service.merchant_name(db),
        invoice_number=o.invoice_number,
        customer=o.customer or None,
        description=f"Invoice {o.invoice_number}" if o.invoice_number else "Counter payment",
        amount_cents=o.amount_cents,
        status=o.status,  # type: ignore[arg-type]
        method=o.method,
        paid_on=o.paid_on,
        language=o.language,
        gateway=gw.mode,  # type: ignore[arg-type]
        form_url=o.form_url if gw.mode == "test" else None,
    )


def _counter_page(db: Session, link_id: str, gw: JccGateway) -> PayPageOut:
    return PayPageOut(
        order_id=link_id,
        kind="counter",
        merchant=service.merchant_name(db),
        description="Counter payment",
        amount_cents=None,
        max_amount_cents=service.MAX_COUNTER_CENTS,
        status="registered",
        gateway=gw.mode,  # type: ignore[arg-type]
    )


@router.get("/pay/{order_id}", response_model=PayPageOut)
async def pay_page(order_id: str, db: DbDep, gw: GatewayDep) -> PayPageOut:
    _check_id(order_id)
    if service.is_counter_link(db, order_id):
        return _counter_page(db, order_id, gw)
    o = service.order_by_id(db, order_id)
    if o is None:
        raise HTTPException(status_code=404, detail="Unknown payment")
    if o.status == "registered":
        # The customer may have paid on JCC's page and the callback not arrived yet.
        try:
            await service.process_callback(db, gw, order_id)
            db.commit()
        except JccError:
            db.rollback()
    return _page(db, o, gw)


def _mock(gw: JccGateway) -> MockJccGateway:
    if not isinstance(gw, MockJccGateway):
        raise HTTPException(status_code=403, detail="Only the mock gateway takes test payments")
    return gw


async def _resolve_order(db: Session, gw: MockJccGateway, order_id: str, body: PayIn) -> JccOrder:
    """The order to act on; a counter link registers a new order for the typed amount."""
    if service.is_counter_link(db, order_id):
        if body.amount_cents is None:
            raise HTTPException(status_code=422, detail="Enter the amount")
        return await service.register_counter_order(db, gw, body.amount_cents, body.language)
    o = service.order_by_id(db, order_id)
    if o is None:
        raise HTTPException(status_code=404, detail="Unknown payment")
    return o


@router.post("/mock/pay/{order_id}", response_model=PayPageOut)
async def mock_pay(order_id: str, body: PayIn, db: DbDep, gw: GatewayDep) -> PayPageOut:
    """The customer pays on the test page; then the gateway "calls back", as JCC would."""
    _check_id(order_id)
    mock = _mock(gw)
    try:
        o = await _resolve_order(db, mock, order_id, body)
        await mock.complete(o.order_id, body.method if body.method in METHODS else "card")
        await service.process_callback(db, mock, o.order_id)
    except JccError as e:
        db.rollback()
        raise _jcc_error(e) from e
    db.commit()
    return _page(db, o, gw)


@router.post("/mock/decline/{order_id}", response_model=PayPageOut)
async def mock_decline(order_id: str, body: PayIn, db: DbDep, gw: GatewayDep) -> PayPageOut:
    _check_id(order_id)
    mock = _mock(gw)
    try:
        o = await _resolve_order(db, mock, order_id, body)
        await mock.decline(o.order_id)
        await service.process_callback(db, mock, o.order_id)
    except JccError as e:
        db.rollback()
        raise _jcc_error(e) from e
    db.commit()
    return _page(db, o, gw)


@router.get("/callback")
async def callback(
    db: DbDep,
    gw: GatewayDep,
    md_order: Annotated[str, Query(alias="mdOrder", max_length=64)],
    order_number: Annotated[str | None, Query(alias="orderNumber", max_length=64)] = None,
    operation: Annotated[str | None, Query(max_length=32)] = None,
    status: Annotated[int | None, Query()] = None,
) -> dict[str, str]:
    """JCC's dynamicCallbackUrl. The parameters only say *which* order changed: its state is
    re-read from the gateway, so a forged callback can't mark anything paid."""
    _check_id(md_order)
    try:
        o = await service.process_callback(db, gw, md_order)
    except JccError as e:
        db.rollback()
        raise _jcc_error(e) from e
    if o is None:
        raise HTTPException(status_code=404, detail="Unknown payment")
    db.commit()
    return {"status": o.status}


@router.get("/orders", response_model=OrdersOut)
def list_orders(db: DbDep, gw: GatewayDep) -> OrdersOut:
    rows = db.scalars(select(JccOrder).order_by(JccOrder.id.desc())).all()
    paid = [o for o in rows if o.status in ("paid", "refunded")]
    return OrdersOut(
        gateway=gw.mode,  # type: ignore[arg-type]
        received_cents=sum(o.amount_cents - o.refunded_cents for o in paid),
        orders=[_order_out(o) for o in rows],
    )


@router.get("/counter", response_model=CounterOut)
def counter(db: DbDep, gw: GatewayDep) -> CounterOut:
    settings = get_settings()
    link = service.counter_link_id(db)
    db.commit()
    url = service.counter_url(settings, link)
    return CounterOut(link_id=link, url=url, svg=service.qr_svg(url), gateway=gw.mode)  # type: ignore[arg-type]


@router.post("/orders/{order_id}/refund", response_model=OrderOut)
async def refund(order_id: str, db: DbDep, gw: GatewayDep) -> OrderOut:
    _check_id(order_id)
    locks.hold(db, f"jcc-refund:{order_id}")  # one refund at a time per order
    o = service.order_by_id(db, order_id)
    if o is None:
        raise HTTPException(status_code=404, detail="Unknown payment")
    try:
        await service.refund(db, gw, o)
    except JccError as e:
        db.rollback()
        raise _jcc_error(e) from e
    db.commit()
    return _order_out(o)
