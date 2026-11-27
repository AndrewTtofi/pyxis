"""Jinius (Bank of Cyprus business platform) integration interface.

Covers what the app needs from Jinius: issued invoices (to find overdue ones), supplier
bills to pay, and marketplace sales (as revenue history). Money is integer cents.

The network features (J2 supplier invitations, J3 Tenders, J4 Marketplace shop) are mocked: Jinius
has no public API yet, so `MockJiniusClient` keeps their state in the `jinius_state` table and the
real `JiniusApiClient` raises until the organisers share the API contract.
"""

from abc import ABC, abstractmethod
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class InvoiceStatus(StrEnum):
    OPEN = "open"
    OVERDUE = "overdue"
    PAID = "paid"
    CANCELLED = "cancelled"


class Invoice(BaseModel):
    invoice_id: str
    number: str
    customer_id: str | None = None
    customer_name: str
    customer_email: str | None = None
    issue_date: date
    due_date: date
    amount_cents: int
    currency: str = "EUR"
    status: InvoiceStatus
    paid_date: date | None = None
    # "public" (a government body, school or municipality) or "private"; None when unknown
    customer_type: str | None = None


class Bill(BaseModel):
    """A supplier invoice the business has to pay."""

    bill_id: str
    supplier_id: str
    supplier_name: str
    supplier_iban: str
    supplier_bic: str | None = None
    description: str
    due_date: date
    latest_date: date  # last day payable within the supplier's terms
    amount_cents: int
    currency: str = "EUR"


class Sale(BaseModel):
    sale_id: str
    date: date
    channel: str
    amount_cents: int
    currency: str = "EUR"


# ---- Network features (mocked until the Jinius API is shared) ---------------------------------
class JiniusUnavailable(Exception):
    """This Jinius feature can't be reached (no Jinius account connected, or no API yet)."""


class NetworkMember(BaseModel):
    """Is a business on the Jinius network? (looked up by our supplier id)"""

    supplier_id: str
    on_jinius: bool
    invited: bool = False
    invited_at: datetime | None = None


class Invitation(BaseModel):
    invitation_id: str
    supplier_id: str
    supplier_name: str
    email: str
    message: str
    status: Literal["invited", "joined"] = "invited"
    sent_at: datetime


class TenderInvitee(BaseModel):
    """A marketplace supplier asked to bid, with its listing (quality, price, delivery)."""

    offer_id: str
    supplier: str
    listing: dict[str, Any] = Field(default_factory=dict)  # the Offer as listed on the marketplace


class TenderRequest(BaseModel):
    reference: str  # the buyer's own reference (Pyxis: the cost-cut item id)
    category: str
    title: str
    title_el: str
    quantity: int  # units a year
    unit: str
    unit_el: str
    invitees: list[TenderInvitee]


class TenderReply(BaseModel):
    reply_id: str
    offer_id: str
    supplier: str
    unit_price_cents: int
    delivery_days: int
    valid_days: int = 30
    received_at: datetime


class Tender(BaseModel):
    tender_id: str
    reference: str
    category: str
    title: str
    title_el: str
    quantity: int
    unit: str
    unit_el: str
    invitees: list[TenderInvitee]
    status: Literal["open", "replies_in", "awarded"] = "open"
    created_at: datetime
    replies_due_at: datetime
    replies: list[TenderReply] = Field(default_factory=list)
    awarded_reply_id: str | None = None
    awarded_at: datetime | None = None


class ShopProduct(BaseModel):
    product_id: str
    name: str
    name_el: str
    unit: str
    unit_el: str
    price_cents: int


class ShopDraft(BaseModel):
    name: str
    name_el: str
    city: str
    products: list[ShopProduct]


class Shop(ShopDraft):
    shop_id: str
    status: Literal["draft", "in_review", "live"] = "draft"
    created_at: datetime
    preview_path: str  # where the app shows the preview (the public page exists once it is live)
    public_url: str | None = None


class JiniusNetwork(ABC):
    """Supplier invitations, Tenders and the Marketplace shop."""

    @abstractmethod
    async def network_status(self, supplier_ids: list[str]) -> list[NetworkMember]:
        """Which of these suppliers are on Jinius (or already invited)."""

    @abstractmethod
    async def invite_supplier(
        self, supplier_id: str, supplier_name: str, email: str, message: str
    ) -> Invitation: ...

    @abstractmethod
    async def create_tender(self, request: TenderRequest) -> Tender: ...

    @abstractmethod
    async def list_tenders(self) -> list[Tender]:
        """Every tender, newest first, with the replies received so far."""

    @abstractmethod
    async def award_tender(self, tender_id: str, reply_id: str) -> Tender: ...

    async def simulate_replies(self, tender_id: str) -> Tender:
        """Demo control: make the suppliers' replies arrive now (mock gateway only)."""
        raise JiniusUnavailable("Only the mock Jinius gateway can simulate replies")

    @abstractmethod
    async def create_shop(self, draft: ShopDraft) -> Shop: ...

    @abstractmethod
    async def get_shop(self) -> Shop | None: ...


class JiniusClient(JiniusNetwork):
    """Invoices, bills and sales; the network features come from JiniusNetwork."""

    @abstractmethod
    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]: ...

    @abstractmethod
    async def get_invoice(self, invoice_id: str) -> Invoice: ...

    @abstractmethod
    async def list_sales(self, start: date, end: date) -> list[Sale]: ...

    @abstractmethod
    async def list_bills(self) -> list[Bill]:
        """Unpaid supplier invoices (purchase documents)."""
