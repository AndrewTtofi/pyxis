"""Jinius backed by api/fixtures/jinius/*.json. Used when MOCK_MODE=true."""

from datetime import date

from app.integrations.fixtures import load_fixture
from app.integrations.jinius.base import Invoice, InvoiceStatus, JiniusClient, Sale


class MockJiniusClient(JiniusClient):
    def __init__(self) -> None:
        self._invoices = [Invoice(**i) for i in load_fixture("jinius/invoices.json")]
        self._sales = [Sale(**s) for s in load_fixture("jinius/sales.json")]

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return [i for i in self._invoices if status is None or i.status == status]

    async def get_invoice(self, invoice_id: str) -> Invoice:
        for invoice in self._invoices:
            if invoice.invoice_id == invoice_id:
                return invoice
        raise KeyError(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return [s for s in self._sales if start <= s.date <= end]
