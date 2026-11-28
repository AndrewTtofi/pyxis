"""Bank of Cyprus sandbox client.

Sources: developer.bankofcyprus.com ("How to access and call our APIs", "How to test our APIs")
and BoC's official Postman collection ("Sandbox samples" zip), read 2026-11-26/27.
docs/boc-api-reference.md has the full summary. Record each call that works in
docs/api-notes.md.

Implemented: OAuth (both tokens), subscription create/complete/get/revoke, accounts,
balances, statements, single PSD2 payment, B2B mass payments (+ status). Added and verified
live on 2026-11-27 (docs/api-notes.md, "More operations"): funds check, utility billers and
bill payments (a mass-payment row with companyCode), standing orders, payroll group payments,
cancelling a pending B2B payment, and loan facts from the account. Verified end to end
against the live sandbox on 2026-11-27 (all but the single payment, which Pyxis doesn't use);
the recorded calls are in docs/api-notes.md and tests/fixtures/boc/live.

Live gotchas (details where they are handled): the authorize URL must have the raw redirect
URI and `state` before `subscriptionid` (_authorize_url); account reads need the four
user-session headers or the sandbox stops after 4 calls (_ais_get); POST /v1/massPayments
answers 200 with an empty body, so the outcome is read from GET /v1/massPayments?filename=.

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
                     status INPROGRESS -> status ACTV. The portal says 180 days; the sandbox
                     gives 90 (duration.endDate).

Payments
--------
- Single payment: POST {signer} (header tppId: singpaymentdata) -> JWS -> POST /v1/payments/initiate
  -> authorize URL with paymentid -> user token -> POST /v1/payments/{id}/execute -> CPLT.
- Mass payments (B2B): POST {signer} with {"filename", "numberOfTransactions", "massPayments": [
  {debtor{bankId,accountId}, massPaymentCreditor{bankId,accountId}, chargesPaidBy,
   chargesAccount{bankId,accountId}, amount{amount,currency}, description{line1..4},
   endToEndId, executionDate, valueDate}]} -> JWS -> app token + subscriptionId ->
  POST /v1/massPayments (200, empty body) -> GET /v1/massPayments?filename=... -> PDNG per
  payment until a signatory approves the batch in 1bank (no API for that).
"""

import logging
import time
import uuid
from datetime import date
from typing import Any
from urllib.parse import urlencode

import httpx

from app import metrics
from app.integrations.bank import boc_parsing as p
from app.integrations.bank.base import (
    Account,
    Balance,
    BankClient,
    BulkPaymentResult,
    Consent,
    ConsentRequest,
    FundsCheck,
    GroupPaymentRequest,
    GroupPaymentResult,
    LoanFacts,
    PaymentInitiation,
    PaymentRequest,
    PaymentResult,
    PaymentStatus,
    StandingOrderRequest,
    StandingOrderResult,
    Transaction,
    UtilityBiller,
)

log = logging.getLogger(__name__)


class BankApiError(RuntimeError):
    def __init__(self, method: str, url: str, status: int, body: str) -> None:
        super().__init__(f"{method} {url} -> HTTP {status}: {body[:500]}")
        self.status = status
        self.body = body


class BocSandboxClient(BankClient):
    metrics_mode = "live"  # pyxis_integration_calls{mode=...} (app/metrics.py)

    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        sign_url: str,
        origin_user_id: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
        ais_cache_seconds: float = 300.0,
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
        # Account-information responses, keyed by (url, subscription, params). See _ais_get.
        self.ais_cache_seconds = ais_cache_seconds
        self._ais_cache: dict[tuple, tuple[float, Any]] = {}
        self._session_id = str(uuid.uuid4())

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
        grant = form.get("grant_type", "")
        try:
            async with self._http() as client:
                response = await client.post(url, data=data, headers={"Accept": "application/json"})
        except Exception:
            metrics.count_token("boc", grant, ok=False)
            raise
        log.info("BoC POST %s (%s) -> %s", url, grant, response.status_code)
        metrics.count_token("boc", grant, ok=response.status_code < 400)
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

    async def _ais_get(
        self, url: str, subscription_id: str, params: dict[str, str] | None = None
    ) -> Any:
        """GET an account-information resource, cached briefly and sent as "user present".

        Verified live 2026-11-27: without the user-session headers the sandbox allows only 4
        calls per subscription and endpoint ("...has reached the max number of requests ...
        without the user participation", HTTP 400, errorCode 037: the PSD2 4-a-day rule).
        With `loginTimeStamp`, `customerIP`, `customerDevice` and `customerSessionId` (all
        four are needed) the call counts as made with the user present. Pyxis only reads
        accounts while the owner is using the app, and the short cache keeps one page load
        from repeating the same call.
        """
        key = (url, subscription_id, tuple(sorted((params or {}).items())))
        hit = self._ais_cache.get(key)
        if hit and time.time() < hit[0]:
            return hit[1]
        data = await self._request(
            "GET",
            url,
            token=await self._get_app_token(),
            subscription_id=subscription_id,
            headers=self._user_present_headers(),
            params=params,
        )
        if self.ais_cache_seconds > 0:
            self._ais_cache[key] = (time.time() + self.ais_cache_seconds, data)
        return data

    def _user_present_headers(self) -> dict[str, str]:
        return {
            "loginTimeStamp": str(int(time.time())),
            "customerIP": "127.0.0.1",
            "customerDevice": "pyxis-web",
            "customerSessionId": self._session_id,
        }

    def clear_cache(self) -> None:
        self._ais_cache.clear()

    def _authorize_url(self, redirect_uri: str, state: str = "", **params: str) -> str:
        """The consent/approval URL, in the exact shape the sandbox gateway accepts.

        Verified live 2026-11-27: after the user consents, BoC's login app rebuilds this URL
        as `response_type, redirect_uri (NOT percent-encoded), scope, client_id, state,
        subscriptionid|paymentid` plus its own `rstate`, and the gateway rejects it with
        `?error=badstate` unless our original query string had exactly that form. So the
        redirect URI stays raw and `state` goes before the subscription/payment id.
        """
        query = [
            ("response_type", "code"),
            ("redirect_uri", redirect_uri),
            ("scope", "UserOAuth2Security"),
            ("client_id", self.client_id),
        ]
        if state:
            query.append(("state", state))
        query += list(params.items())
        return f"{self.base_url}/oauth2/authorize?{urlencode(query, safe=':/')}"

    # --- Consent ------------------------------------------------------------------
    async def create_consent(self, redirect_uri: str, state: str = "") -> ConsentRequest:
        body = {
            "accounts": {
                "transactionHistory": True,
                "balance": True,
                "details": True,
                "checkFundsAvailability": True,
            },
            # Payments the owner approves in Pyxis (supplier runs); capped, not open-ended.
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
            authorize_url=self._authorize_url(redirect_uri, state, subscriptionid=sub_id),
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
        self.clear_cache()
        await self._request(
            "DELETE",
            f"{self.base_url}/v1/subscriptions/{subscription_id}",
            token=await self._get_app_token(),
        )

    # --- Account information ----------------------------------------------------
    async def list_accounts(self, subscription_id: str) -> list[Account]:
        data = await self._ais_get(f"{self.base_url}/v1/accounts", subscription_id)
        return [p.parse_account(a) for a in p.unwrap_list(data, "accounts", "account")]

    async def get_balance(self, subscription_id: str, account_id: str) -> Balance:
        data = await self._ais_get(
            f"{self.base_url}/v1/accounts/{account_id}/balance", subscription_id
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
        data = await self._ais_get(
            f"{self.base_url}/v1/accounts/{account_id}/statement", subscription_id, params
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
        filename = f"PYXIS{int(time.time())}"
        rows = []
        for i, pay in enumerate(payments, start=1):
            when = p.format_date(pay.execution_date or date.today())
            debtor = self._party(pay.debtor_account_id or "", self.BOC_BIC)
            creditor: dict[str, str] = self._party(pay.creditor_account_id, pay.creditor_bank_id)
            if pay.company_code:
                # A utility bill: biller code + bill number (verified live 2026-11-27)
                creditor = {
                    "bankId": pay.creditor_bank_id or self.BOC_BIC,
                    "accountId": pay.creditor_account_id,
                    "companyCode": pay.company_code,
                    "beneficiaryName": pay.creditor_name[:35],
                }
            rows.append(
                {
                    "debtor": debtor,
                    "massPaymentCreditor": creditor,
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
        # Live sandbox: HTTP 200 with an empty body. The per-payment outcome comes from
        # GET /v1/massPayments?filename=..., read straight after (best effort).
        body = p.first(data) if data else {}
        result = BulkPaymentResult(
            batch_id=filename,
            status=p.payment_status(
                str(p.get_ci(body, "status", "code", default="PENDING")).upper(), "pending"
            ),
            payment_count=len(rows),
            total_cents=sum(x.amount_cents for x in payments),
            bank_reference=p.get_ci(body, "refNumber", "referenceNumber", "massPaymentId"),
            raw_status=str(p.get_ci(body, "status", "code", default="SUBMITTED")),
        )
        try:
            status = await self.get_bulk_payment_status(filename, subscription_id)
        except BankApiError as e:
            log.warning("BoC mass payment %s submitted; status lookup failed: %s", filename, e)
            return result
        return status.model_copy(
            update={
                "total_cents": result.total_cents,
                "bank_reference": result.bank_reference or status.bank_reference,
            }
        )

    async def get_bulk_payment_status(
        self, filename: str, subscription_id: str | None = None
    ) -> BulkPaymentResult:
        """GET /v1/massPayments?filename=... -> one status per payment (live: `PDNG` until a
        signatory approves the batch in 1bank; there is no API approval step)."""
        data = p.first(
            await self._request(
                "GET",
                f"{self.base_url}/v1/massPayments",
                token=await self._get_app_token(),
                subscription_id=subscription_id,
                origin_user=True,
                headers={"lang": "en"},
                params={"filename": filename},
            )
        )
        items = p.get_ci(data, "massPaymentStatus", default=[]) or []
        codes = [
            str(p.get_ci(p.get_ci(i, "status", default={}) or {}, "code", default="")).upper()
            for i in items
        ]
        ids = [
            str(p.get_ci(p.get_ci(i, "massPayment", default={}) or {}, "paymentId", default=""))
            for i in items
        ]
        count = int(p.get_ci(data, "numberOfTransactions", default=len(items)) or 0)
        valid = int(p.get_ci(data, "numberOfValidPayments", default=count) or 0)
        invalid = int(p.get_ci(data, "numberOfInvalidPayments", default=0) or 0)
        if count and invalid >= count:
            status = PaymentStatus.REJECTED
        elif codes and all(c in ("CPLT", "ACSC", "COMPLETED") for c in codes):
            status = PaymentStatus.COMPLETED
        else:
            status = PaymentStatus.PENDING
        raw = ",".join(sorted(set(codes))) or "SUBMITTED"
        return BulkPaymentResult(
            batch_id=filename,
            status=status,
            payment_count=count,
            total_cents=p.to_cents(p.get_ci(data, "totalAmountOfValidPayments", default=0)),
            bank_reference=filename,
            raw_status=raw,
            payment_ids=[i for i in ids if i],
            valid_count=valid,
            invalid_count=invalid,
        )

    # --- More operations, verified live 2026-11-27 (docs/api-notes.md, "More operations") ----
    def _session_headers(self) -> dict[str, str]:
        """PSD2 initiate-style user-session headers (note the spelling `customerIp`)."""
        return {
            "lang": "en",
            "loginTimeStamp": str(int(time.time())),
            "customerDevice": "pyxis-web",
            "customerIp": "127.0.0.1",
            "customerSessionId": self._session_id,
        }

    async def check_funds(
        self, subscription_id: str, account_id: str, amount_cents: int
    ) -> FundsCheck:
        """POST /v1/payments/fundAvailability: 200 with an empty body = the account covers it;
        HTTP 400 errorCode 011 "Transaction Amount is greater than available balance" = no."""
        try:
            await self._request(
                "POST",
                f"{self.base_url}/v1/payments/fundAvailability",
                token=await self._get_app_token(),
                subscription_id=subscription_id,
                headers=self._user_present_headers(),
                json={
                    "bankId": self.BOC_BIC,
                    "accountId": account_id,
                    "transaction": {"amount": p.from_cents(amount_cents), "currency": "EUR"},
                },
            )
        except BankApiError as e:
            if e.status == 400 and '"011"' in e.body.replace(" ", ""):
                return FundsCheck(
                    account_id=account_id,
                    amount_cents=amount_cents,
                    available=False,
                    source="bank",
                )
            raise
        return FundsCheck(
            account_id=account_id, amount_cents=amount_cents, available=True, source="bank"
        )

    async def list_utility_billers(self, subscription_id: str) -> list[UtilityBiller]:
        """GET /v1/payments/utilityBillCompanies (needs subscriptionId; 24 billers live)."""
        data = await self._request(
            "GET",
            f"{self.base_url}/v1/payments/utilityBillCompanies",
            token=await self._get_app_token(),
            subscription_id=subscription_id,
            origin_user=True,
        )
        rows = p.unwrap_list(p.first(data) if isinstance(data, list) else data, "utilityCompanies")
        return [
            UtilityBiller(
                code=str(p.get_ci(r, "companyCode", default="")),
                name=str(p.get_ci(r, "companyName", default="")),
                amount_check_digit=bool(p.get_ci(r, "amountCheckDigit", default=False)),
                account_check_digit=bool(p.get_ci(r, "accountCheckDigit", default=False)),
            )
            for r in rows
        ]

    async def _own_account(self, subscription_id: str, kind: str) -> str:
        accounts = await self.list_accounts(subscription_id)
        match = next((a for a in accounts if a.type.upper() == kind), None)
        if match is None:
            raise BankApiError("GET", "accounts", 409, f"No {kind.lower()} account in the consent")
        return match.account_id

    async def create_standing_order(
        self, order: StandingOrderRequest, subscription_id: str
    ) -> StandingOrderResult:
        """Signed body -> POST /v1/payments/standingOrder/initiate. The unsigned body returns
        HTTP 500; signed, the sandbox answers authCodeNeeded + standingOrder{paymentId, PDNG}."""
        debtor = order.debtor_account_id or await self._own_account(subscription_id, "CURRENT")
        creditor = order.creditor_account_id or await self._own_account(subscription_id, "SAVINGS")
        body = {
            "frequency": order.frequency,
            "debtor": {"bankId": self.BOC_BIC, "accountId": debtor},
            "creditor": {
                "bankId": self.BOC_BIC,
                "accountId": creditor,
                "name": order.creditor_name[:35],
            },
            "recurringAmount": {
                "amount": p.from_cents(order.amount_cents),
                "currency": order.currency,
            },
            "startDate": p.format_date(order.start_date),
            "lastPaymentDate": p.format_date(order.last_date),
            "description": order.description[:70],
            "referenceId": order.reference[:35],
        }
        data = p.first(
            await self._request(
                "POST",
                f"{self.base_url}/v1/payments/standingOrder/initiate",
                token=await self._get_app_token(),
                subscription_id=subscription_id,
                headers=self._session_headers(),
                json=await self._sign(body),
            )
        )
        so = p.get_ci(data, "standingOrder", "getstandingOrder", default={}) or {}
        code = str(
            p.get_ci(p.get_ci(so, "status", default={}) or {}, "code", default="PDNG")
        ).upper()
        return StandingOrderResult(
            order_id=str(p.get_ci(so, "paymentId", "refNumber", default=order.reference)),
            reference=str(p.get_ci(so, "refNumber", default=order.reference)),
            status=p.payment_status(code),
            raw_status=code,
            authorization_needed=bool(p.get_ci(data, "authCodeNeeded", default=False)),
            debtor_account_id=debtor,
            creditor_account_id=creditor,
        )

    async def submit_group_payment(
        self, payment: GroupPaymentRequest, subscription_id: str
    ) -> GroupPaymentResult:
        """Signed body -> POST /v1/payments/groupPayments (B2B). Unsigned returns HTTP 500;
        signed, the sandbox answers {paymentId, status{code: CPLT, refNumber}}."""
        total = sum(x.amount_cents for x in payment.lines)
        body = {
            "filename": f"PYXISPAY{int(time.time())}",
            "endToEndId": payment.reference[:35],
            "numberOfTransactions": len(payment.lines),
            "totalAmount": f"{p.from_cents(total):.2f}",
            "type": payment.kind,
            "executionDate": p.format_date(payment.execution_date),
            "debtor": {"bankId": self.BOC_BIC, "accountId": payment.debtor_account_id},
            "companyInfo": {"identification": payment.company_id, "name": payment.company_name},
            "groupPayments": [
                {
                    "groupPaymentCreditor": {
                        "bankId": x.bic or self.BOC_BIC,
                        "accountId": x.iban,
                        "beneficiaryName": x.name[:35],
                    },
                    "amount": p.from_cents(x.amount_cents),
                    "description": {
                        "line1": (x.description or payment.reference)[:35],
                        "line2": "",
                        "line3": "",
                        "line4": "",
                    },
                }
                for x in payment.lines
            ],
        }
        data = p.first(
            await self._request(
                "POST",
                f"{self.base_url}/v1/payments/groupPayments",
                token=await self._get_app_token(),
                subscription_id=subscription_id,
                origin_user=True,
                headers={"lang": "en"},
                json=await self._sign(body),
            )
        )
        status = p.get_ci(data, "status", default={}) or {}
        code = str(p.get_ci(status, "code", default="PDNG")).upper()
        return GroupPaymentResult(
            payment_id=str(p.get_ci(data, "paymentId", default=body["filename"])),
            status=p.payment_status(code),
            raw_status=code,
            bank_reference=p.get_ci(status, "refNumber"),
            count=len(payment.lines),
            total_cents=total,
        )

    async def cancel_bulk_payment(
        self, subscription_id: str, batch_id: str, payment_ids: list[str]
    ) -> list[str]:
        """DELETE /v1/b2bPayments/{paymentId} per payment (200, empty body); the mass-payment
        status then reads RJCT for each cancelled row."""
        done = []
        for pid in payment_ids:
            await self._request(
                "DELETE",
                f"{self.base_url}/v1/b2bPayments/{pid}",
                token=await self._get_app_token(),
                subscription_id=subscription_id,
                origin_user=True,
                headers={"lang": "en"},
            )
            done.append(pid)
        return done

    async def list_loans(self, subscription_id: str) -> list[LoanFacts]:
        """Loan accounts in the consent, with the schedule fields GET /v1/accounts/{id} carries
        (maturityDate, lastPaymentDate, nextPaymentDate, remainingInstallments, interestRate)."""
        loans = []
        for acc in await self.list_accounts(subscription_id):
            if "LOAN" not in acc.type.upper():
                continue
            raw = p.first(
                await self._ais_get(
                    f"{self.base_url}/v1/accounts/{acc.account_id}", subscription_id
                )
            )
            balances = p.get_ci(raw, "balances", default=[]) or []
            current = next(
                (b for b in balances if str(p.get_ci(b, "balanceType", default="")).upper()
                 == "CURRENT"),
                balances[0] if balances else None,
            )  # fmt: skip
            rate = p.get_ci(raw, "interestRate")
            remaining = p.get_ci(raw, "remainingInstallments")
            loans.append(
                LoanFacts(
                    account_id=acc.account_id,
                    name=acc.name,
                    currency=acc.currency,
                    balance_cents=p.to_cents(p.get_ci(current, "amount")) if current else None,
                    interest_rate_pct=float(rate) if rate not in (None, "") else None,
                    next_payment_date=p.parse_date(p.get_ci(raw, "nextPaymentDate")),
                    last_payment_date=p.parse_date(p.get_ci(raw, "lastPaymentDate")),
                    maturity_date=p.parse_date(p.get_ci(raw, "maturityDate")),
                    remaining_installments=int(remaining) if remaining not in (None, "") else None,
                )
            )
        return loans
