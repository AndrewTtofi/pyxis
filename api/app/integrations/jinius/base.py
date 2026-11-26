"""Jinius (Bank of Cyprus business platform) integration interface.

Covers what the app needs from Jinius: issued invoices (to find overdue ones), supplier
bills to pay, and marketplace sales (as revenue history). Money is integer cents.
"""

from abc import ABC, abstractmethod
from datetime import date
from enum import StrEnum

from pydantic import BaseModel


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


class JiniusClient(ABC):
    @abstractmethod
    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]: ...

    @abstractmethod
    async def get_invoice(self, invoice_id: str) -> Invoice: ...

    @abstractmethod
    async def list_sales(self, start: date, end: date) -> list[Sale]: ...

    @abstractmethod
    async def list_bills(self) -> list[Bill]:
        """Unpaid supplier invoices (purchase documents)."""
