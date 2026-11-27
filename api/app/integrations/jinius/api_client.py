"""Jinius API client (STUB: no calls implemented yet).

As of 2026-11-26 there is no public Jinius API documentation. The hackathon offers a prize
for "best use of the Jinius APIs", so the organisers are expected to hand out the API
contract and credentials at the event. Until then:

- Auth: an API key from the Jinius account settings (JINIUS_API_KEY), sent as a header.
  The header name and format are UNVERIFIED; take them from the docs given at the event.
- Base URL: JINIUS_API_BASE_URL, UNVERIFIED.
- Map their invoice and sale payloads onto `Invoice` / `Sale` in jinius/base.py
  (dates -> `date`, amounts -> integer cents, status -> InvoiceStatus).
- Record every working request/response in docs/api-notes.md.
"""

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

_TODO = "JiniusApiClient is a stub; set MOCK_MODE=true or implement this call."
# The network features (supplier invitations, Tenders, Marketplace shop) have no documented
# endpoints at all yet; they raise JiniusUnavailable so the routers answer 503, not 500.
_NOT_YET = "Not available until the Jinius API is shared; use MOCK_MODE=true for the mock gateway."


class JiniusApiClient(JiniusClient):
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        """List issued invoices, optionally filtered by status."""
        raise NotImplementedError(_TODO)

    async def get_invoice(self, invoice_id: str) -> Invoice:
        """Fetch one invoice."""
        raise NotImplementedError(_TODO)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        """Marketplace sales between two dates (inclusive)."""
        raise NotImplementedError(_TODO)

    async def list_bills(self) -> list[Bill]:
        """Unpaid supplier invoices."""
        raise NotImplementedError(_TODO)

    # ---- Network features (J2-J4): no public contract yet ----------------------------------------
    async def network_status(self, supplier_ids: list[str]) -> list[NetworkMember]:
        """Look up suppliers on the Jinius business network (by VAT number once mapped)."""
        raise JiniusUnavailable(_NOT_YET)

    async def invite_supplier(
        self, supplier_id: str, supplier_name: str, email: str, message: str
    ) -> Invitation:
        """Send a Jinius invitation to a supplier."""
        raise JiniusUnavailable(_NOT_YET)

    async def create_tender(self, request: TenderRequest) -> Tender:
        """Publish a Request for Tender (Premium plan and up)."""
        raise JiniusUnavailable(_NOT_YET)

    async def list_tenders(self) -> list[Tender]:
        """The buyer's tenders with their bids."""
        raise JiniusUnavailable(_NOT_YET)

    async def award_tender(self, tender_id: str, reply_id: str) -> Tender:
        """Award a tender to one bid."""
        raise JiniusUnavailable(_NOT_YET)

    async def create_shop(self, draft: ShopDraft) -> Shop:
        """Create a Marketplace shop draft with products."""
        raise JiniusUnavailable(_NOT_YET)

    async def get_shop(self) -> Shop | None:
        """The business's Marketplace shop, if any."""
        raise JiniusUnavailable(_NOT_YET)
