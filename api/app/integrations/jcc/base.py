"""JCC Gateway interface, mirroring the REST API's `.do` methods and their JSON shapes.

Docs: https://gateway.jcc.com.cy/developer/en/integration/api/rest.html (docs/api-landscape.md §5).
Amounts are minor units (cents) and currencies ISO 4217 numeric (978 = EUR), as in the real API.
Field names keep JCC's camelCase so a real response parses into the same models.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import IntEnum

from pydantic import BaseModel, Field

from app.metrics import MeteredClient

EUR = 978


class OrderStatus(IntEnum):
    """`orderStatus` in getOrderStatusExtended.do."""

    REGISTERED = 0  # order registered, not paid
    PRE_AUTHORISED = 1  # amount held (two-phase payment)
    DEPOSITED = 2  # paid
    REVERSED = 3  # authorisation cancelled
    REFUNDED = 4
    ACS_INITIATED = 5  # 3-D Secure in progress
    DECLINED = 6


class JccError(Exception):
    """A non-zero `errorCode` from the gateway (or the gateway could not be reached)."""

    def __init__(self, error_code: str, error_message: str) -> None:
        super().__init__(f"JCC error {error_code}: {error_message}")
        self.error_code = error_code
        self.error_message = error_message


class RegisterResponse(BaseModel):
    """register.do: the order id (mdOrder) and the payment page to send the customer to."""

    orderId: str
    formUrl: str


class CardAuthInfo(BaseModel):
    pan: str | None = None  # masked, e.g. 411111**1111
    expiration: str | None = None
    cardholderName: str | None = None
    paymentSystem: str | None = None  # VISA | MASTERCARD | ...


class PaymentAmountInfo(BaseModel):
    paymentState: str = "CREATED"  # CREATED | APPROVED | DEPOSITED | DECLINED | REVERSED | REFUNDED
    approvedAmount: int = 0
    depositedAmount: int = 0
    refundedAmount: int = 0


class Attribute(BaseModel):
    name: str
    value: str


class OrderStatusResponse(BaseModel):
    """getOrderStatusExtended.do (the fields Pyxis uses; the real response has more)."""

    errorCode: str = "0"
    errorMessage: str = "Success"
    orderNumber: str
    orderStatus: int | None = None  # OrderStatus; absent when the order is unknown
    actionCode: int = 0
    actionCodeDescription: str = ""
    amount: int
    currency: str = str(EUR)
    date: int | None = None  # epoch milliseconds
    orderDescription: str = ""
    attributes: list[Attribute] = Field(default_factory=list)
    cardAuthInfo: CardAuthInfo | None = None
    paymentAmountInfo: PaymentAmountInfo = Field(default_factory=PaymentAmountInfo)
    # Non-standard but harmless: which wallet paid (the real API reports it under paymentWay)
    paymentWay: str | None = None


class SimpleResponse(BaseModel):
    """refund.do / reverse.do / deposit.do."""

    errorCode: str = "0"
    errorMessage: str = "Success"


class JccGateway(MeteredClient, ABC):
    """What Pyxis needs from JCC: create an order (a pay link), read its status, refund it."""

    mode: str = "mock"
    metrics_provider = "jcc"

    @abstractmethod
    async def register(
        self,
        order_number: str,
        amount_cents: int,
        currency: int = EUR,
        return_url: str = "",
        description: str = "",
        language: str = "en",
        dynamic_callback_url: str | None = None,
    ) -> RegisterResponse: ...

    @abstractmethod
    async def status(self, order_id: str) -> OrderStatusResponse: ...

    @abstractmethod
    async def refund(self, order_id: str, amount_cents: int) -> SimpleResponse: ...
