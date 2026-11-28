"""Real Jinius with the mock gateway for what the API doesn't have, and the demo-story overlay.

`LiveJiniusClient` (JINIUS_STORY=off): invoices, bills, sales, shops, legal-entity checks,
remittances and payment records go to the Jinius Integrations API. The features it has no endpoint
for (supplier invitations, Tenders, creating a shop) go to the mock gateway when they are listed in
JINIUS_MOCK_FEATURES, and answer 503 (JiniusUnavailable) otherwise.

`OverlayJiniusClient` (JINIUS_STORY=overlay, mirrors BOC_STORY=overlay): every read still makes
the real call (token, invoice lists, shops), so the integration is exercised live, but the
invoices, bills and sales returned are the demo scenario's, so the pitch story holds. A failed
live call is logged and recorded in `live_status`, never shown as an error. The BoC batch's
remittance advice file is validated live (no money moves); submitting one (JINIUS_REMITTANCE_MODE=
pay) goes to the mock, since the demo's suppliers and IBANs are fictional.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable
from datetime import UTC, date, datetime
from typing import Any, TypeVar

from app.integrations.jinius.api_client import JiniusApiClient
from app.integrations.jinius.base import (
    Bill,
    Invitation,
    Invoice,
    InvoiceStatus,
    JiniusClient,
    NetworkMember,
    RemittanceAdvice,
    RemittanceCheck,
    RemittanceSubmission,
    Sale,
    Shop,
    ShopDraft,
    Tender,
    TenderRequest,
)
from app.integrations.jinius.mock import MockJiniusClient

log = logging.getLogger(__name__)
T = TypeVar("T")
FEATURES = ("invites", "tenders", "shop")


class LiveJiniusClient(JiniusClient):
    def __init__(
        self, live: JiniusApiClient, mock: MockJiniusClient, mocked: set[str] | None = None
    ) -> None:
        self.live = live
        self.mock = mock
        self.mocked = set(FEATURES if mocked is None else mocked)
        self.live_status: dict[str, Any] = {"ok": None, "at": None, "error": None}

    def _net(self, feature: str) -> JiniusClient:
        return self.mock if feature in self.mocked else self.live

    def feature_sources(self) -> dict[str, str]:
        """Where each capability comes from, for /integrations and the reference doc."""
        out = {k: "jinius" for k in ("invoices", "bills", "sales", "remittance")}
        for f in FEATURES:
            out[f] = "mock" if f in self.mocked else "unavailable"
        out["shop"] = "jinius+mock" if "shop" in self.mocked else "jinius"
        return out

    # ---- Documents ------------------------------------------------------------------------------
    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return await self.live.list_invoices(status)

    async def get_invoice(self, invoice_id: str) -> Invoice:
        return await self.live.get_invoice(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        return await self.live.list_sales(start, end)

    async def list_bills(self) -> list[Bill]:
        return await self.live.list_bills()

    # ---- Network (J2-J4) ----------------------------------------------------------------------
    async def network_status(self, supplier_ids: list[str]) -> list[NetworkMember]:
        return await self._net("invites").network_status(supplier_ids)

    async def invite_supplier(
        self, supplier_id: str, supplier_name: str, email: str, message: str
    ) -> Invitation:
        return await self._net("invites").invite_supplier(
            supplier_id, supplier_name, email, message
        )

    async def create_tender(self, request: TenderRequest) -> Tender:
        return await self._net("tenders").create_tender(request)

    async def list_tenders(self) -> list[Tender]:
        return await self._net("tenders").list_tenders()

    async def award_tender(self, tender_id: str, reply_id: str) -> Tender:
        return await self._net("tenders").award_tender(tender_id, reply_id)

    async def simulate_replies(self, tender_id: str) -> Tender:
        return await self._net("tenders").simulate_replies(tender_id)

    async def get_shop(self) -> Shop | None:
        """The real Marketplace shop if the legal entity has one, else the mock draft."""
        shop = await self.live.get_shop()
        if shop is None and "shop" in self.mocked:
            return await self.mock.get_shop()
        return shop

    async def create_shop(self, draft: ShopDraft) -> Shop:
        shop = await self.live.get_shop()
        if shop is not None:
            return shop
        return await self._net("shop").create_shop(draft)

    # ---- Payments and remittances -------------------------------------------------------------
    async def validate_remittance(self, advice: RemittanceAdvice) -> RemittanceCheck:
        return await self.live.validate_remittance(advice)

    async def submit_remittance(self, advice: RemittanceAdvice) -> RemittanceSubmission:
        return await self.live.submit_remittance(advice)

    async def remittance_status(self, processing_id: str) -> RemittanceSubmission:
        return await self.live.remittance_status(processing_id)

    async def mark_bill_paid(
        self, bill: Bill, paid_on: date, reference: str, comment: str = ""
    ) -> dict[str, Any]:
        if bill.source != "jinius":
            return {"invoice_id": bill.bill_id, "status": "not_a_jinius_invoice"}
        return await self.live.mark_bill_paid(bill, paid_on, reference, comment)

    async def einvoice_status(self, invoice_id: str) -> dict[str, Any]:
        return await self.live.einvoice_status(invoice_id)


class OverlayJiniusClient(LiveJiniusClient):
    async def _probe(self, call: Awaitable[Any]) -> None:
        """Make the live call; remember whether it worked, never fail the request."""
        at = datetime.now(UTC).isoformat(timespec="seconds")
        try:
            await call
            self.live_status = {"ok": True, "at": at, "error": None}
        except Exception as e:  # noqa: BLE001 - a probe must never break the demo story
            log.warning("Jinius live call failed (overlay keeps the demo story): %s", e)
            self.live_status = {"ok": False, "at": at, "error": str(e)[:300]}

    def feature_sources(self) -> dict[str, str]:
        out = super().feature_sources()
        out.update(invoices="demo+live", bills="demo+live", sales="demo+live")
        return out

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        await self._probe(self.live.list_invoices())
        return await self.mock.list_invoices(status)

    async def get_invoice(self, invoice_id: str) -> Invoice:
        return await self.mock.get_invoice(invoice_id)

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        await self._probe(self.live.list_shops())
        return await self.mock.list_sales(start, end)

    async def list_bills(self) -> list[Bill]:
        await self._probe(self.live.list_bills())
        return await self.mock.list_bills()

    async def get_shop(self) -> Shop | None:
        if "shop" in self.mocked:
            await self._probe(self.live.list_shops())
            return await self.mock.get_shop()
        return await self.live.get_shop()

    async def create_shop(self, draft: ShopDraft) -> Shop:
        return await self._net("shop").create_shop(draft)

    async def submit_remittance(self, advice: RemittanceAdvice) -> RemittanceSubmission:
        # The demo's suppliers and IBANs are fictional: never initiate real payments for them.
        return await self.mock.submit_remittance(advice)

    async def remittance_status(self, processing_id: str) -> RemittanceSubmission:
        return await self.mock.remittance_status(processing_id)

    async def einvoice_status(self, invoice_id: str) -> dict[str, Any]:
        return await self.mock.einvoice_status(invoice_id)
