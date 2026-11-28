"""A mock JCC gateway (JCC_MODE=mock, the default): no account, no real money.

It keeps the gateway's side of every order in the `jcc_state` row, answers with the real API's
shapes, and sends the customer to Pyxis's own neutral test page (`/pay/<orderId>`) instead of
JCC's hosted checkout. `complete` and `decline` stand in for what the customer does on that page.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.integrations.jcc.base import (
    EUR,
    Attribute,
    CardAuthInfo,
    JccError,
    JccGateway,
    OrderStatus,
    OrderStatusResponse,
    PaymentAmountInfo,
    RegisterResponse,
    SimpleResponse,
)
from app.models import JccState

STATE_ID = 1
METHODS = ("card", "apple_pay", "google_pay")
# JCC's published test card (Visa), masked as the gateway reports it
TEST_PAN = "411111**1111"
DECLINE_CODE, DECLINE_TEXT = 116, "Insufficient funds (test)"


def load_state(db: Session, for_update: bool = False) -> JccState:
    """The single JCC state row, created on first use."""
    row = db.get(JccState, STATE_ID, with_for_update=for_update)
    if row is None:
        row = JccState(id=STATE_ID, data={})
        db.add(row)
        db.flush()
    return row


class MockJccGateway(JccGateway):
    metrics_mode = "mock"  # pyxis_integration_calls{mode=...} (app/metrics.py)
    mode = "mock"

    def __init__(self, db: Session, pay_base_url: str) -> None:
        self.db = db
        self.pay_base_url = pay_base_url.rstrip("/")

    # ---- storage ------------------------------------------------------------------------
    def _orders(self, for_update: bool = False) -> tuple[JccState, dict[str, Any]]:
        row = load_state(self.db, for_update)
        data = dict(row.data or {})
        orders = dict(data.get("mock_orders") or {})
        return row, orders

    def _save(self, row: JccState, orders: dict[str, Any]) -> None:
        row.data = {**(row.data or {}), "mock_orders": orders}
        flag_modified(row, "data")
        self.db.flush()

    def _get(self, order_id: str, for_update: bool = False) -> tuple[JccState, dict, dict]:
        row, orders = self._orders(for_update)
        order = orders.get(order_id)
        if order is None:
            raise JccError("6", "Order not found")  # the real API's "unknown order" code
        return row, orders, dict(order)

    # ---- JCC REST methods ---------------------------------------------------------------
    async def register(
        self,
        order_number: str,
        amount_cents: int,
        currency: int = EUR,
        return_url: str = "",
        description: str = "",
        language: str = "en",
        dynamic_callback_url: str | None = None,
    ) -> RegisterResponse:
        if amount_cents <= 0:
            raise JccError("4", "Amount is invalid")
        if currency != EUR:
            raise JccError("7", "Currency is not supported")
        row, orders = self._orders(for_update=True)
        if any(o["orderNumber"] == order_number for o in orders.values()):
            raise JccError("1", "Order with this number was already processed")
        order_id = str(uuid.uuid4())
        lang = language if language in ("en", "el") else "en"
        form_url = f"{self.pay_base_url}/pay/{order_id}?lang={lang}"
        orders[order_id] = {
            "orderNumber": order_number,
            "orderStatus": int(OrderStatus.REGISTERED),
            "amount": amount_cents,
            "currency": str(currency),
            "description": description,
            "language": lang,
            "returnUrl": return_url,
            "callbackUrl": dynamic_callback_url,
            "date": int(datetime.now(UTC).timestamp() * 1000),
            "actionCode": 0,
            "actionCodeDescription": "",
            "method": None,
            "deposited": 0,
            "refunded": 0,
        }
        self._save(row, orders)
        return RegisterResponse(orderId=order_id, formUrl=form_url)

    async def status(self, order_id: str) -> OrderStatusResponse:
        _, _, o = self._get(order_id)
        paid = o["orderStatus"] in (OrderStatus.DEPOSITED, OrderStatus.REFUNDED)
        state = {
            OrderStatus.REGISTERED: "CREATED",
            OrderStatus.DEPOSITED: "DEPOSITED",
            OrderStatus.REFUNDED: "REFUNDED",
            OrderStatus.REVERSED: "REVERSED",
            OrderStatus.DECLINED: "DECLINED",
        }.get(OrderStatus(o["orderStatus"]), "CREATED")
        return OrderStatusResponse(
            orderNumber=o["orderNumber"],
            orderStatus=o["orderStatus"],
            actionCode=o["actionCode"],
            actionCodeDescription=o["actionCodeDescription"],
            amount=o["amount"],
            currency=o["currency"],
            date=o["date"],
            orderDescription=o["description"],
            attributes=[Attribute(name="mdOrder", value=order_id)],
            cardAuthInfo=(
                CardAuthInfo(
                    pan=TEST_PAN,
                    expiration="203412",
                    cardholderName="TEST CARDHOLDER",
                    paymentSystem="VISA",
                )
                if paid or o["orderStatus"] == OrderStatus.DECLINED
                else None
            ),
            paymentAmountInfo=PaymentAmountInfo(
                paymentState=state,
                approvedAmount=o["amount"] if paid else 0,
                depositedAmount=o["deposited"],
                refundedAmount=o["refunded"],
            ),
            paymentWay=o["method"],
        )

    async def refund(self, order_id: str, amount_cents: int) -> SimpleResponse:
        row, orders, o = self._get(order_id, for_update=True)
        if o["orderStatus"] not in (OrderStatus.DEPOSITED, OrderStatus.REFUNDED):
            raise JccError("7", "Payment must be in a correct state")
        if amount_cents <= 0 or o["refunded"] + amount_cents > o["deposited"]:
            raise JccError("7", "Refund amount exceeds deposited amount")
        o["refunded"] += amount_cents
        if o["refunded"] == o["deposited"]:
            o["orderStatus"] = int(OrderStatus.REFUNDED)
        orders[order_id] = o
        self._save(row, orders)
        return SimpleResponse()

    # ---- the customer on the test page (mock only) --------------------------------------
    async def complete(self, order_id: str, method: str) -> OrderStatusResponse:
        """The customer pays (test card, Apple Pay or Google Pay): one-phase, so deposited."""
        if method not in METHODS:
            raise JccError("5", "Unknown payment method")
        row, orders, o = self._get(order_id, for_update=True)
        if o["orderStatus"] != OrderStatus.REGISTERED:
            raise JccError("7", "Payment must be in a correct state")
        o.update(
            orderStatus=int(OrderStatus.DEPOSITED),
            deposited=o["amount"],
            method=method,
            actionCode=0,
            actionCodeDescription="",
        )
        orders[order_id] = o
        self._save(row, orders)
        return await self.status(order_id)

    async def decline(self, order_id: str) -> OrderStatusResponse:
        row, orders, o = self._get(order_id, for_update=True)
        if o["orderStatus"] != OrderStatus.REGISTERED:
            raise JccError("7", "Payment must be in a correct state")
        o.update(
            orderStatus=int(OrderStatus.DECLINED),
            actionCode=DECLINE_CODE,
            actionCodeDescription=DECLINE_TEXT,
        )
        orders[order_id] = o
        self._save(row, orders)
        return await self.status(order_id)
