"""Jinius Integrations API client (v3). Our summary of the docs: docs/jinius-api-reference.md.

- Auth: OAuth 2.0 client credentials. `POST {base}/oauth/token` (form: grant_type=
  client_credentials, client_id, client_secret) -> a JWT `access_token`, `expires_in` 300 s live
  and no refresh token. Every call sends `Authorization: Bearer <token>`; the token carries the
  legal entity (a `legalEntity` claim), so there is no entity id header.
  The token is reused until shortly before it expires, and fetched again once on a 401.
- Lists are paginated (`page`, `pageSize`, answer `pageResponse.totalPages`); we read every page.
- Errors come as `{"StatusCode": "...", "Detail": "..."}` (sometimes plain text) with the HTTP
  status. Anything that stops a call (auth, 5xx, timeouts, network) becomes `JiniusUnavailable`,
  which the API answers as 503 like the other "not available" cases; a 404 on one document is a
  KeyError (as in the mock).
- No endpoints exist for supplier invitations, Tenders or creating a Marketplace shop: those raise
  JiniusUnavailable here and the factory routes them to the mock gateway (JINIUS_MOCK_FEATURES).
- Idempotency: the API takes no idempotency key. Natural keys do the job: a remittance's
  `remittanceAdviceId` (we check `processingIds?batchNo=` before submitting), and a manual payment
  is skipped when the invoice already shows one with our reference.
"""

from __future__ import annotations

import json
import logging
import re
import time
import uuid
from datetime import date
from typing import Any

import httpx

from app import metrics
from app.integrations.jinius import parsing as p
from app.integrations.jinius.base import (
    Bill,
    Invitation,
    Invoice,
    InvoiceStatus,
    JiniusClient,
    JiniusUnavailable,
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

log = logging.getLogger(__name__)

PAGE_SIZE = 100
MAX_PAGES = 50  # 5,000 documents: plenty for a small business, and bounds a runaway loop
TOKEN_MARGIN_S = 60
NO_ENDPOINT = (
    "The Jinius Integrations API has no endpoint for {what}; "
    "keep '{feature}' in JINIUS_MOCK_FEATURES to use the mock gateway."
)


class JiniusApiError(JiniusUnavailable):
    """A Jinius call failed. `status` is the HTTP status (0 = no answer)."""

    def __init__(self, method: str, path: str, status: int, code: str, detail: str) -> None:
        super().__init__(
            f"Jinius {method} {path} -> {status or 'no answer'} {code}: {detail}"[:600]
        )
        self.status = status
        self.code = code
        self.detail = detail


def _error_of(resp: httpx.Response) -> tuple[str, str]:
    try:
        body = resp.json()
    except ValueError:
        return "", resp.text[:300]
    if isinstance(body, dict):
        code = body.get("StatusCode") or body.get("statusCode") or body.get("error") or ""
        detail = body.get("Detail") or body.get("detail") or body.get("error_description") or ""
        return str(code), str(detail or body)[:300]
    return "", str(body)[:300]


class JiniusApiClient(JiniusClient):
    metrics_mode = "live"  # pyxis_integration_calls{mode=...} (app/metrics.py)

    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        *,
        timeout_s: float = 20.0,
        cache_s: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout_s = timeout_s
        self.cache_s = cache_s
        self._transport = transport
        self._token: str | None = None
        self._refresh_token: str | None = None
        self._token_expires_at = 0.0
        self._cache: dict[tuple, tuple[float, Any]] = {}
        # Suppliers seen on payable invoices are on Jinius by definition.
        self._known_suppliers: dict[str, dict[str, str | None]] = {}

    # ---- HTTP plumbing ---------------------------------------------------------------------------
    def _http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=self._transport, timeout=self.timeout_s)

    async def _token_request(self, form: dict[str, str]) -> dict[str, Any]:
        try:
            body = await self._token_call(form)
        except JiniusApiError:
            metrics.count_token("jinius", form.get("grant_type", ""), ok=False)
            raise
        metrics.count_token("jinius", form.get("grant_type", ""), ok=True)
        return body

    async def _token_call(self, form: dict[str, str]) -> dict[str, Any]:
        try:
            async with self._http() as http:
                resp = await http.post(
                    f"{self.base_url}/oauth/token",
                    data=form,
                    headers={"Accept": "application/json"},
                )
        except httpx.HTTPError as e:
            raise JiniusApiError("POST", "/oauth/token", 0, type(e).__name__, str(e)) from e
        if resp.status_code != 200:
            code, detail = _error_of(resp)
            raise JiniusApiError("POST", "/oauth/token", resp.status_code, code, detail)
        body = resp.json()
        if not body.get("access_token"):
            raise JiniusApiError("POST", "/oauth/token", 200, "NoToken", "no access_token")
        return body

    async def token(self, force: bool = False) -> str:
        """A valid access token: cached, refreshed with the refresh token when Jinius gave one
        (falling back to the client credentials), or a new client-credentials token."""
        if not force and self._token and time.monotonic() < self._token_expires_at:
            return self._token
        body = None
        if self._refresh_token:
            try:
                body = await self._token_request(
                    {
                        "grant_type": "refresh_token",
                        "refresh_token": self._refresh_token,
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                    }
                )
            except JiniusApiError as e:
                log.info("Jinius refresh_token grant failed (%s); using client credentials", e)
        if body is None:
            body = await self._token_request(
                {
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                }
            )
        self._token = body["access_token"]
        self._refresh_token = body.get("refresh_token") or None
        expires = float(body.get("expires_in") or 300)
        self._token_expires_at = time.monotonic() + max(expires - TOKEN_MARGIN_S, expires / 2)
        return self._token

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url = f"{self.base_url}{path}"
        for attempt in (1, 2):
            headers = {
                "Authorization": f"Bearer {await self.token(force=attempt == 2)}",
                "Accept": "application/json",
            }
            try:
                async with self._http() as http:
                    resp = await http.request(method, url, headers=headers, **kwargs)
            except httpx.HTTPError as e:
                raise JiniusApiError(method, path, 0, type(e).__name__, str(e)) from e
            if resp.status_code == 401 and attempt == 1:
                continue  # expired or revoked token: fetch a new one once
            return resp
        return resp  # pragma: no cover

    async def _json(
        self, method: str, path: str, *, ok: tuple[int, ...] = (200, 201, 202), **kwargs: Any
    ) -> Any:
        resp = await self._request(method, path, **kwargs)
        if resp.status_code == 404:
            code, detail = _error_of(resp)
            raise KeyError(f"{path}: {detail or code or 'not found'}")
        if resp.status_code not in ok:
            code, detail = _error_of(resp)
            raise JiniusApiError(method, path, resp.status_code, code, detail)
        if not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text

    async def _get_list(self, path: str, params: dict[str, Any]) -> Any:
        """GET a list endpoint, cached for `cache_s`. The remittance lists answer an empty result
        as 404 with the normal body (seen live), so a 404 with a JSON object is just empty."""
        key = (path, tuple(sorted(params.items())))
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < self.cache_s:
            return hit[1]
        resp = await self._request("GET", path, params=params)
        if resp.status_code not in (200, 404):
            code, detail = _error_of(resp)
            raise JiniusApiError("GET", path, resp.status_code, code, detail)
        try:
            body = resp.json() if resp.content else {}
        except ValueError:
            body = {}
        if resp.status_code == 404 and (not isinstance(body, dict) or "StatusCode" in body):
            body = {}
        self._cache[key] = (time.monotonic(), body)
        return body

    async def _pages(self, path: str, key: str, params: dict[str, Any] | None = None) -> list:
        out: list = []
        page = 1
        while page <= MAX_PAGES:
            q = {**(params or {}), "page": page, "pageSize": PAGE_SIZE}
            body = await self._get_list(path, q) or {}
            out.extend(body.get(key) or [])
            total_pages = int((body.get("pageResponse") or {}).get("totalPages") or 1)
            if page >= total_pages:
                break
            page += 1
        return out

    def clear_cache(self) -> None:
        self._cache.clear()

    # ---- Invoices (receivable), bills (payable), sales (marketplace orders) ----------------------
    async def receivable_documents(self, **filters: Any) -> list[dict[str, Any]]:
        return await self._pages("/v3/invoices/receivable", "documents", filters)

    async def payable_documents(self, **filters: Any) -> list[dict[str, Any]]:
        return await self._pages("/v3/invoices/payable", "documents", filters)

    async def list_invoices(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        today = date.today()
        invoices = [p.invoice_from_doc(d, today) for d in await self.receivable_documents()]
        return [i for i in invoices if status is None or i.status == status]

    async def document(self, invoice_id: str) -> dict[str, Any]:
        """One invoice; KeyError when there is none. Jinius ids are GUIDs: other ids (the demo's
        INV-0001) never reach Jinius, which answers them 403 live. Unknown GUIDs are 404."""
        try:
            uuid.UUID(invoice_id)
        except ValueError:
            raise KeyError(invoice_id) from None
        try:
            return await self._json("GET", f"/v3/invoices/{invoice_id}")
        except JiniusApiError as e:
            if e.status == 400:
                raise KeyError(invoice_id) from e
            raise

    async def get_invoice(self, invoice_id: str) -> Invoice:
        return p.invoice_from_doc(await self.document(invoice_id), date.today())

    async def list_bills(self) -> list[Bill]:
        bills = [b for b in map(p.bill_from_doc, await self.payable_documents()) if b]
        for b in bills:
            self._known_suppliers[b.supplier_id] = {
                "VatNumber": b.supplier_vat,
                "TaxIdentificationNumber": b.supplier_tin,
                "CompanyRegistrationNumber": b.supplier_reg_no,
            }
        return bills

    async def list_shops(self) -> list[dict[str, Any]]:
        body = await self._get_list("/v3/marketplace/shops", {}) or {}
        return body.get("shops") or []

    async def list_orders(self, shop_id: str, start: date, end: date) -> list[dict[str, Any]]:
        return await self._pages(
            f"/v3/marketplace/orders/shop/{shop_id}",
            "orders",
            {"createdDateFrom": start.isoformat(), "createdDateTo": end.isoformat()},
        )

    async def list_sales(self, start: date, end: date) -> list[Sale]:
        sales: list[Sale] = []
        for shop in await self.list_shops():
            for order in await self.list_orders(str(shop.get("shopId")), start, end):
                s = p.sale_from_order(order)
                if s and start <= s.date <= end:
                    sales.append(s)
        return sales

    # ---- Legal entities --------------------------------------------------------------------------
    async def legal_entity_exists(
        self, vat: str | None = None, tin: str | None = None, reg_no: str | None = None
    ) -> bool:
        params = {
            k: v
            for k, v in (
                ("VatNumber", vat),
                ("TaxIdentificationNumber", tin),
                ("CompanyRegistrationNumber", reg_no),
            )
            if v
        }
        if len(params) < 2:  # Jinius needs at least two of the three (400 otherwise)
            return False
        resp = await self._request("GET", "/v3/legalEntities/exists", params=params)
        if resp.status_code in (400, 404):
            return False
        if resp.status_code != 200:
            code, detail = _error_of(resp)
            raise JiniusApiError("GET", "/v3/legalEntities/exists", resp.status_code, code, detail)
        return resp.text.strip().lower() == "true"

    async def search_legal_entities(
        self, vat: str | None = None, tin: str | None = None, reg_no: str | None = None
    ) -> list[dict[str, Any]]:
        """Under development at Jinius: needs at least two of the three fields."""
        params = {
            k: v
            for k, v in (
                ("VatNumber", vat),
                ("TaxIdentificationNumber", tin),
                ("CompanyRegistrationNumber", reg_no),
            )
            if v
        }
        try:
            body = await self._json("GET", "/v3/legalEntities", params=params)
        except KeyError:
            return []
        return (body or {}).get("legalEntities") or []

    async def network_status(self, supplier_ids: list[str]) -> list[NetworkMember]:
        out = []
        for sid in supplier_ids:
            if sid in self._known_suppliers:
                on = True
            else:  # an unknown supplier: Jinius needs two tax fields we don't have
                on = False
            out.append(NetworkMember(supplier_id=sid, on_jinius=on))
        return out

    # ---- No equivalent in the Jinius Integrations API --------------------------------------------
    async def invite_supplier(
        self, supplier_id: str, supplier_name: str, email: str, message: str
    ) -> Invitation:
        raise JiniusUnavailable(NO_ENDPOINT.format(what="supplier invitations", feature="invites"))

    async def create_tender(self, request: TenderRequest) -> Tender:
        raise JiniusUnavailable(NO_ENDPOINT.format(what="Tenders", feature="tenders"))

    async def list_tenders(self) -> list[Tender]:
        raise JiniusUnavailable(NO_ENDPOINT.format(what="Tenders", feature="tenders"))

    async def award_tender(self, tender_id: str, reply_id: str) -> Tender:
        raise JiniusUnavailable(NO_ENDPOINT.format(what="Tenders", feature="tenders"))

    async def create_shop(self, draft: ShopDraft) -> Shop:
        existing = await self.get_shop()
        if existing:
            return existing
        raise JiniusUnavailable(NO_ENDPOINT.format(what="creating a shop", feature="shop"))

    async def get_shop(self) -> Shop | None:
        shops = await self.list_shops()
        return p.shop_from_details(shops[0]) if shops else None

    # ---- Payments: record a payment made outside Jinius ------------------------------------------
    async def mark_bill_paid(
        self, bill: Bill, paid_on: date, reference: str, comment: str = ""
    ) -> dict[str, Any]:
        """`POST /v3/invoices/{id}/markAsPaid` as the recipient (a manual payment the issuer then
        accepts). Skipped if the invoice is paid already or shows a payment with this reference."""
        doc = await self.document(bill.bill_id)
        if doc.get("status") == p.PAID:
            return {"invoice_id": bill.bill_id, "status": "already_paid"}
        if any((x.get("referenceNumber") or "") == reference for x in doc.get("payments") or []):
            return {"invoice_id": bill.bill_id, "status": "already_recorded"}
        body = {
            "paymentAmount": p.euros(bill.amount_cents),
            "paymentMethod": "Other",
            "invoicePaymentDate": f"{paid_on.isoformat()}T00:00:00Z",
            "referenceNumber": reference[:35],
            "comments": comment[:200],
        }
        out = await self._json("POST", f"/v3/invoices/{bill.bill_id}/markAsPaid", json=body)
        self.clear_cache()
        return {"invoice_id": bill.bill_id, "status": (out or {}).get("status") or "recorded"}

    async def einvoice_status(self, invoice_id: str) -> dict[str, Any]:
        doc = await self.document(invoice_id)
        return {
            "invoice_id": doc.get("id"),
            "document_number": doc.get("documentNumber"),
            "jinius_status": doc.get("status"),
        }

    # ---- Remittance management ------------------------------------------------------------------
    @staticmethod
    def _file(advice: RemittanceAdvice) -> tuple[str, bytes, str]:
        # Jinius's naming convention: YYYYMMDD_BatchNo_{2-3 company initials}
        batch = re.sub(r"[^A-Za-z0-9-]", "", advice.remittance_advice_id)
        name = f"{advice.execution_date:%Y%m%d}_{batch}_PX.json"
        body = json.dumps(p.remittance_file(advice), separators=(",", ":")).encode()
        return name, body, "application/json"

    async def validate_remittance(self, advice: RemittanceAdvice) -> RemittanceCheck:
        body = await self._json(
            "POST",
            "/v3/remittances/filevalidation",
            files={"file": self._file(advice)},
            data={"remittanceExecutionMethod": "Mass"},
        )
        body = body or {}
        return RemittanceCheck(
            status=body.get("remittanceValidationStatus") or "Unknown",
            errors=body.get("validationErrors") or [],
        )

    async def processing_ids(self, batch_no: str) -> list[dict[str, Any]]:
        self._cache.pop(("/v3/remittances/processingIds", (("batchNo", batch_no),)), None)
        body = await self._get_list("/v3/remittances/processingIds", {"batchNo": batch_no})
        return (body or {}).get("remittanceProcessStatuses") or []

    async def submit_remittance(self, advice: RemittanceAdvice) -> RemittanceSubmission:
        """Jinius initiates the payments in 1bank (a signatory approves them there) and emails each
        supplier its remittance advice. Resubmitting a batch number is only allowed after all its
        payments failed, so an earlier submission of this batch is returned instead."""
        for prev in await self.processing_ids(advice.remittance_advice_id):
            if prev.get("remittanceStatus") not in ("Failed", "ValidationFailed"):
                status = await self.remittance_status(str(prev.get("processingId")))
                return status.model_copy(update={"already_submitted": True})
        body = await self._json(
            "POST",
            "/v3/remittances",
            files={"file": self._file(advice)},
            data={"RemittanceExecutionMethod": "Mass"},
        )
        return RemittanceSubmission(
            processing_id=str((body or {}).get("processingStatusId")),
            batch_no=advice.remittance_advice_id,
        )

    async def remittance_status(self, processing_id: str) -> RemittanceSubmission:
        body = await self._json("GET", f"/v3/remittances/{processing_id}") or {}
        return RemittanceSubmission(
            processing_id=processing_id,
            batch_no=body.get("batchNo") or "",
            status=body.get("remittanceStatus") or "Unknown",
            payments_status=(body.get("remittancePaymentsProgress") or {}).get(
                "allRemittancePaymentsStatus"
            )
            or "Unspecified",
            errors=body.get("validationErrors") or [],
        )

    async def sent_remittance_payments(self, batch_no: str | None = None) -> list[dict[str, Any]]:
        params = {"batchNo": batch_no} if batch_no else {}
        return await self._pages("/v3/remittances/sent/payments", "payments", params)
