"""Jinius backed by the demo scenario (app/demo/scenario.py). Used when MOCK_MODE=true."""

from datetime import date

from app.demo.scenario import build_scenario
from app.integrations.jinius.base import Bill, Invoice, InvoiceStatus, JiniusClient, Sale


class MockJiniusClient(JiniusClient):
    def __init__(self, today: date | None = None) -> None:
        self._today = today

    @property
    def _scenario(self):
        return build_scenario(self._today or date.today())

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return [i for i in self._scenario.invoices if status is None or i.status == status]

    async def get_invoice(self, invoice_id: str) -> Invoice:
        for invoice in self._scenario.invoices:
            if invoice.invoice_id == invoice_id:
                return invoice
        raise KeyError(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return [s for s in self._scenario.sales if start <= s.date <= end]

    async def list_bills(self) -> list[Bill]:
        return list(self._scenario.bills)
