"""Jinius for a business whose data comes from an uploaded statement and has no Jinius account
connected: no invoices, no bills, no sales (so no demo invoices leak into real numbers)."""

from datetime import date

from app.integrations.jinius.base import (
    Bill,
    Invitation,
    Invoice,
    InvoiceStatus,
    JiniusClient,
    JiniusUnavailable,
    NetworkMember,
    Sale,
    Shop,
    ShopDraft,
    Tender,
    TenderRequest,
)

_NO_ACCOUNT = "No Jinius account is connected"


class EmptyJiniusClient(JiniusClient):
    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return []

    async def get_invoice(self, invoice_id: str) -> Invoice:
        raise KeyError(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return []

    async def list_bills(self) -> list[Bill]:
        return []

    # Network features: reads are empty, writes need a Jinius account.
    async def network_status(self, supplier_ids: list[str]) -> list[NetworkMember]:
        return []

    async def invite_supplier(
        self, supplier_id: str, supplier_name: str, email: str, message: str
    ) -> Invitation:
        raise JiniusUnavailable(_NO_ACCOUNT)

    async def create_tender(self, request: TenderRequest) -> Tender:
        raise JiniusUnavailable(_NO_ACCOUNT)

    async def list_tenders(self) -> list[Tender]:
        return []

    async def award_tender(self, tender_id: str, reply_id: str) -> Tender:
        raise JiniusUnavailable(_NO_ACCOUNT)

    async def create_shop(self, draft: ShopDraft) -> Shop:
        raise JiniusUnavailable(_NO_ACCOUNT)

    async def get_shop(self) -> Shop | None:
        return None
