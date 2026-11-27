"""Jinius for a business whose data comes from an uploaded statement and has no Jinius account
connected: no invoices, no bills, no sales (so no demo invoices leak into real numbers)."""

from datetime import date

from app.integrations.jinius.base import Bill, Invoice, InvoiceStatus, JiniusClient, Sale


class EmptyJiniusClient(JiniusClient):
    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return []

    async def get_invoice(self, invoice_id: str) -> Invoice:
        raise KeyError(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return []

    async def list_bills(self) -> list[Bill]:
        return []
