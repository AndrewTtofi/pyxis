"""Bank of Cyprus sandbox client.

Sources: developer.bankofcyprus.com ("How to access and call our APIs", "How to test our APIs")
and BoC's official Postman collection ("Sandbox samples" zip), read 2026-11-26/27.
docs/boc-api-reference.md has the full summary. Record each call that works in
docs/api-notes.md.

Implemented: OAuth (both tokens), subscription create/complete/get/revoke, accounts,
balances, statements. Payments (single PSD2 payment and B2B mass payments) are task 5.

Tokens (from the Postman collection)
------------------------------------
- App token (client_credentials, scope TPPOAuth2Security): used for EVERY call except the two below.
- User token (authorization_code, scope UserOAuth2Security): used only for
  PATCH /v1/subscriptions/{id} (activate consent) and POST /v1/payments/{id}/execute.

Headers: Authorization, Content-Type: application/json, journeyId (uuid per call),
timeStamp (Unix epoch seconds). Account and mass-payment calls also send
subscriptionId. Subscription create and mass payments also send originUserId.

Consent flow
------------
create_consent:   app token -> POST /v1/subscriptions -> subscriptionId (status PENDING)
                  -> authorize URL (?response_type=code&redirect_uri&scope=UserOAuth2Security
                     &client_id&subscriptionid=<id>)
complete_consent: code -> user token; app token -> GET /v1/subscriptions/{id} (selectedAccounts)
                  -> user token -> PATCH /v1/subscriptions/{id} with that body and
                     status INPROGRESS -> status ACTV. A subscription is valid for 180 days.

Payments (task 5)
-----------------
- Single payment: POST {signer} (header tppId: singpaymentdata) -> JWS -> POST /v1/payments/initiate
  -> authorize URL with paymentid -> user token -> POST /v1/payments/{id}/execute -> CPLT.
- Mass payments (B2B): POST {signer} with {"filename", "numberOfTransactions", "massPayments": [
  {debtor{bankId,accountId}, massPaymentCreditor{bankId,accountId}, chargesPaidBy,
   chargesAccount{bankId,accountId}, amount{amount,currency}, description{line1..4},
   endToEndId, executionDate, valueDate}]} -> JWS -> app token + subscriptionId ->
  POST /v1/massPayments (201). Status: GET /v1/massPayments?filename=...
"""

import logging
import time
import uuid
from datetime import date
from typing import Any
from urllib.parse import urlencode

import httpx

from app.integrations.bank import boc_parsing as p
from app.integrations.bank.base import (
    Account,
    Balance,
    BankClient,
    BulkPaymentResult,
    Consent,
    ConsentRequest,
    PaymentInitiation,
    PaymentRequest,
    PaymentResult,
    Transaction,
)

log = logging.getLogger(__name__)


class BankApiError(RuntimeError):
    def __init__(self, method: str, url: str, status: int, body: str) -> None:
        super().__init__(f"{method} {url} -> HTTP {status}: {body[:500]}")
        self.status = status
        self.body = body


class BocSandboxClient(BankClient):
    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        sign_url: str,
        origin_user_id: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.sign_url = sign_url
        self.origin_user_id = origin_user_id
        self._transport = transport
        self._app_token: str | None = None
        self._app_token_expires_at = 0.0

    # --- HTTP plumbing ---------------------------------------------------------
    def _http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=self._transport, timeout=30.0)

    async def _request(
        self,
        method: str,
        url: str,
        *,
        token: str | None = None,
        subscription_id: str | None = None,
        origin_user: bool = False,
        **kwargs: Any,
    ) -> Any:
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "journeyId": str(uuid.uuid4()),
            "timeStamp": str(int(time.time())),
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if subscription_id:
            headers["subscriptionId"] = subscription_id
        if origin_user and self.origin_user_id:
            headers["originUserId"] = self.origin_user_id
        headers.update(kwargs.pop("headers", {}))

        async with self._http() as client:
            response = await client.request(method, url, headers=headers, **kwargs)
        log.info("BoC %s %s -> %s", method, url, response.status_code)
        if response.status_code >= 400:
            raise BankApiError(method, url, response.status_code, response.text)
        if not response.content:
            return None
        return response.json()

    async def _token(self, form: dict[str, str]) -> dict[str, Any]:
        url = f"{self.base_url}/oauth2/token"
        data = {"client_id": self.client_id, "client_secret": self.client_secret, **form}
        async with self._http() as client:
            response = await client.post(url, data=data, headers={"Accept": "application/json"})
        log.info("BoC POST %s (%s) -> %s", url, form.get("grant_type"), response.status_code)
        if response.status_code >= 400:
            raise BankApiError("POST", url, response.status_code, response.text)
        return response.json()

    async def _get_app_token(self) -> str:
        if self._app_token and time.time() < self._app_token_expires_at:
            return self._app_token
        body = await self._token({"grant_type": "client_credentials", "scope": "TPPOAuth2Security"})
        self._app_token = body["access_token"]
        # Refresh a minute early; the docs disagree on lifetime, so cap it at 10 minutes.
        lifetime = min(int(body.get("expires_in", 600)), 600)
        self._app_token_expires_at = time.time() + max(lifetime - 60, 30)
        return self._app_token

    async def _get_user_token(self, auth_code: str) -> str:
        body = await self._token(
            {
                "grant_type": "authorization_code",
                "scope": "UserOAuth2Security",
                "code": auth_code,
            }
        )
        return body["access_token"]

    def _authorize_url(self, redirect_uri: str, **params: str) -> str:
        query = {
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "scope": "UserOAuth2Security",
            "client_id": self.client_id,
            **params,
        }
        return f"{self.base_url}/oauth2/authorize?{urlencode(query)}"

    # --- Consent ------------------------------------------------------------------
    async def create_consent(self, redirect_uri: str, state: str = "") -> ConsentRequest:
        body = {
            "accounts": {
                "transactionHistory": True,
                "balance": True,
                "details": True,
                "checkFundsAvailability": True,
            },
            # Payments the owner approves in Tameio (supplier runs); capped, not open-ended.
            "payments": {"limit": 100, "currency": "EUR", "amount": 50000},
        }
        data = await self._request(
            "POST",
            f"{self.base_url}/v1/subscriptions",
            token=await self._get_app_token(),
            origin_user=True,
            json=body,
        )
        sub_id = str(p.get_ci(p.first(data), "subscriptionId"))
        return ConsentRequest(
            subscription_id=sub_id,
            authorize_url=self._authorize_url(
                redirect_uri, subscriptionid=sub_id, **({"state": state} if state else {})
            ),
        )

    async def _get_subscription_raw(self, subscription_id: str) -> dict[str, Any]:
        data = await self._request(
            "GET",
            f"{self.base_url}/v1/subscriptions/{subscription_id}",
            token=await self._get_app_token(),
        )
        return p.first(data)

    async def complete_consent(self, subscription_id: str, auth_code: str) -> Consent:
        user_token = await self._get_user_token(auth_code)
        current = await self._get_subscription_raw(subscription_id)
        patch = {
            "subscriptionId": subscription_id,
            "status": "INPROGRESS",
            "description": p.get_ci(current, "description", default="SUBSCRIPTION"),
            "selectedAccounts": p.get_ci(current, "selectedAccounts", default=[]) or [],
            "accounts": p.get_ci(current, "accounts", default={}),
            "payments": p.get_ci(current, "payments", default={}),
        }
        expiration = p.get_ci(current, "expirationDate")
        if expiration:
            patch["expirationDate"] = expiration
        data = await self._request(
            "PATCH",
            f"{self.base_url}/v1/subscriptions/{subscription_id}",
            token=user_token,
            json=patch,
        )
        merged = {**current, **p.first(data)}
        merged.setdefault("selectedAccounts", patch["selectedAccounts"])
        return p.parse_consent(merged, fallback_id=subscription_id)

    async def get_consent(self, subscription_id: str) -> Consent:
        raw = await self._get_subscription_raw(subscription_id)
        return p.parse_consent(raw, fallback_id=subscription_id)

    async def revoke_consent(self, subscription_id: str) -> None:
        await self._request(
            "DELETE",
            f"{self.base_url}/v1/subscriptions/{subscription_id}",
            token=await self._get_app_token(),
        )

    # --- Account information ----------------------------------------------------
    async def list_accounts(self, subscription_id: str) -> list[Account]:
        data = await self._request(
            "GET",
            f"{self.base_url}/v1/accounts",
            token=await self._get_app_token(),
            subscription_id=subscription_id,
        )
        return [p.parse_account(a) for a in p.unwrap_list(data, "accounts", "account")]

    async def get_balance(self, subscription_id: str, account_id: str) -> Balance:
        data = await self._request(
            "GET",
            f"{self.base_url}/v1/accounts/{account_id}/balance",
            token=await self._get_app_token(),
            subscription_id=subscription_id,
        )
        return p.parse_balance(p.first(data), account_id)

    async def list_transactions(
        self,
        subscription_id: str,
        account_id: str,
        start: date,
        end: date,
        max_count: int | None = None,
    ) -> list[Transaction]:
        params = {
            "startDate": p.format_date(start),
            "endDate": p.format_date(end),
            # The sample uses maxCount=0, which appears to mean "no limit".
            "maxCount": str(max_count or 0),
        }
        data = await self._request(
            "GET",
            f"{self.base_url}/v1/accounts/{account_id}/statement",
            token=await self._get_app_token(),
            subscription_id=subscription_id,
            params=params,
        )
        rows = p.unwrap_list(p.first(data), "transaction", "transactions")
        txs = [p.parse_transaction(t, account_id) for t in rows]
        txs.sort(key=lambda t: t.posting_date, reverse=True)
        return txs[:max_count] if max_count else txs

    # --- Payments ------------------------------------------------------------------
    BOC_BIC = "BCYPCY2N"

    async def _sign(self, body: dict[str, Any]) -> dict[str, Any]:
        """Sandbox-only signing simulation: returns the JWS {payload, signatures}."""
        return await self._request(
            "POST",
            self.sign_url,
            headers={"tppId": "singpaymentdata", "env": "Sandbox"},
            json=body,
        )

    def _party(self, account_id: str, bank_id: str | None) -> dict[str, str]:
        return {"bankId": bank_id or "", "accountId": account_id}

    async def initiate_payment(
        self, payment: PaymentRequest, redirect_uri: str
    ) -> PaymentInitiation:
        signed = await self._sign(
            {
                "debtor": self._party(payment.debtor_account_id or "", ""),
                "creditor": self._party(payment.creditor_account_id, payment.creditor_bank_id),
                "transactionAmount": {
                    "amount": p.from_cents(payment.amount_cents),
                    "currency": payment.currency,
                },
                "paymentDetails": payment.reference[:140],
            }
        )
        now = str(int(time.time()))
        data = await self._request(
            "POST",
            f"{self.base_url}/v1/payments/initiate",
            token=await self._get_app_token(),
            headers={
                "lang": "en",
                "loginTimeStamp": now,
                "customerDevice": str(uuid.uuid4()),
                "customerIp": "127.0.0.1",
                "customerSessionId": str(uuid.uuid4()),
            },
            json=signed,
        )
        body = p.first(data)
        pay = p.get_ci(body, "payment", default={}) or {}
        payment_id = str(p.get_ci(pay, "paymentId", default=p.get_ci(body, "paymentId")))
        charges = sum(
            p.to_cents(p.get_ci(c, "value")) for c in p.get_ci(pay, "charges", default=[]) or []
        )
        return PaymentInitiation(
            payment_id=payment_id,
            authorize_url=self._authorize_url(redirect_uri, paymentid=payment_id),
            charges_cents=charges,
        )

    async def execute_payment(self, payment_id: str, auth_code: str) -> PaymentResult:
        user_token = await self._get_user_token(auth_code)
        data = p.first(
            await self._request(
                "POST",
                f"{self.base_url}/v1/payments/{payment_id}/execute",
                token=user_token,
                json={},
            )
        )
        code = str(p.get_ci(data, "code", "status", default="")).upper()
        return PaymentResult(
            payment_id=payment_id,
            status=p.payment_status(code),
            bank_reference=p.get_ci(data, "refNumber"),
        )

    async def get_payment_status(self, payment_id: str) -> PaymentResult:
        data = p.first(
            await self._request(
                "GET",
                f"{self.base_url}/v1/payments/{payment_id}/status",
                token=await self._get_app_token(),
            )
        )
        code = str(p.get_ci(data, "status", "code", default="")).upper()
        return PaymentResult(
            payment_id=payment_id,
            status=p.payment_status(code),
            bank_reference=p.get_ci(data, "refNumber"),
        )

    async def submit_bulk_payment(
        self, payments: list[PaymentRequest], subscription_id: str | None = None
    ) -> BulkPaymentResult:
        """B2B mass payment: sign the batch in the sandbox, then POST /v1/massPayments."""
        if not payments:
            raise ValueError("A bulk payment needs at least one payment")
        filename = f"TAMEIO{int(time.time())}"
        rows = []
        for i, pay in enumerate(payments, start=1):
            when = p.format_date(pay.execution_date or date.today())
            debtor = self._party(pay.debtor_account_id or "", self.BOC_BIC)
            rows.append(
                {
                    "debtor": debtor,
                    "massPaymentCreditor": self._party(
                        pay.creditor_account_id, pay.creditor_bank_id
                    ),
                    "chargesPaidBy": "DEBTOR",
                    "chargesAccount": debtor,
                    "amount": {"amount": p.from_cents(pay.amount_cents), "currency": pay.currency},
                    "description": {
                        "line1": pay.creditor_name[:35],
                        "line2": pay.reference[:35],
                        "line3": "",
                        "line4": "",
                    },
                    "endToEndId": (pay.end_to_end_id or f"{filename}-{i}")[:35],
                    "executionDate": when,
                    "valueDate": when,
                }
            )
        signed = await self._sign(
            {"filename": filename, "numberOfTransactions": len(rows), "massPayments": rows}
        )
        data = await self._request(
            "POST",
            f"{self.base_url}/v1/massPayments",
            token=await self._get_app_token(),
            subscription_id=subscription_id,
            origin_user=True,
            headers={"lang": "en"},
            json=signed,
        )
        body = p.first(data) if data else {}
        raw = str(p.get_ci(body, "status", "code", default="SUBMITTED"))
        return BulkPaymentResult(
            batch_id=filename,
            status=p.payment_status(raw.upper(), default="pending"),
            payment_count=len(rows),
            total_cents=sum(x.amount_cents for x in payments),
            bank_reference=p.get_ci(body, "refNumber", "referenceNumber", "massPaymentId"),
            raw_status=raw,
        )
