"""Bank of Cyprus sandbox client (STUB: no calls implemented yet).

Source: developer.bankofcyprus.com, read 2026-11-26
("How to access and call our APIs", "How to test our APIs", PSD2 and B2B plan pages).
The portal only gives sample requests, not schemas. Anything marked UNVERIFIED must be
checked against a real sandbox call, and the working request/response recorded in
docs/api-notes.md. See docs/boc-api-reference.md for the full summary.

Base URLs
---------
- PSD2 sandbox:  https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/psd2   (BOC_API_BASE_URL)
- Sandbox signer: https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/jwssignverifyapi/sign
- Paths: the samples use `/v1/...` and the API catalogue lists `/v2/...`. UNVERIFIED which
  one the sandbox accepts.

OAuth2 (two tokens)
-------------------
1. App token: POST {base}/oauth2/token (form-encoded)
       grant_type=client_credentials, client_id, client_secret, scope=TPPOAuth2Security
   -> {access_token, token_type, expires_in: 3600, ...}. Used to create subscriptions/payments.
2. User consent: redirect the browser to
       GET {base}/oauth2/authorize?response_type=code&redirect_uri=...&scope=UserOAuth2Security
           &client_id=...&subscriptionid=<id>        (or &paymentid=<id> for a payment)
   The user logs in and approves; the bank redirects to redirect_uri?code=...
3. User token: POST {base}/oauth2/token
       grant_type=authorization_code, client_id, client_secret, code, scope=UserOAuth2Security
   Used for GET/PATCH subscription and payment execute.
redirect_uri must exactly match the one registered on the BoC app (BOC_REDIRECT_URI).

Common headers
--------------
Authorization: Bearer <token>, Content-Type: application/json, journeyId: <uuid4 per call>,
timeStamp: <epoch/ISO, UNVERIFIED format>, and on account calls: subscriptionId: <id>.
The samples spell these with inconsistent casing. Headers are case-insensitive in HTTP, but
the gateway's behaviour is UNVERIFIED.

PSD2 account information flow
-----------------------------
create_consent:
    app token -> POST {base}/v1/subscriptions
        {"accounts": {"transactionHistory": true, "balance": true, "details": true,
                      "checkFundsAvailability": true},
         "payments": {"limit": ..., "currency": "EUR", "amount": ...}}
    -> {"subscriptionId": ..., "status": "PENDING", ...}
    -> authorize_url with subscriptionid=<subscriptionId>
complete_consent:
    code -> user token -> GET {base}/v1/subscriptions/{id} (shows the selectedAccounts the user
    picked) -> PATCH {base}/v1/subscriptions/{id} with the GET body, status "INPROGRESS" and
    selectedAccounts [{"accountId": ...}] -> response status "ACTV". Valid 180 days.
revoke_consent:      DELETE {base}/v2/subscriptions/{id}
list_accounts:       GET {base}/v1/accounts   (header subscriptionId)
                     -> [{accountId, IBAN, accountName, accountType, currency,
                         balances: [{amount, balanceType: AVAILABLE|CURRENT}], ...}]
get_balance:         GET {base}/v1/accounts/{accountId}/balance
list_transactions:   GET {base}/v1/accounts/{accountId}/statement
                         ?startDate=dd/mm/yyyy&endDate=dd/mm/yyyy&maxCount=N
                     -> {"account": {...}, "transaction": [{id, dcInd: DEBIT|CREDIT,
                         transactionAmount: {amount, currency}, description, postingDate,
                         valueDate, transactionType}]}
Dates are dd/mm/yyyy and amounts are decimals, so convert them to `date` and integer cents here.

PSD2 payment flow (single payment, completes live in the sandbox)
-----------------------------------------------------------------
initiate_payment:
    1. Sign: POST {signer} with header tppId: singpaymentdata, body
         {"debtor": {"bankId", "accountId"}, "creditor": {"bankId", "accountId"},
          "transactionAmount": {"amount", "currency"}, "paymentDetails": ...}
       -> {"payload": ..., "signatures": [{"protected": ..., "signature": ...}]} (RS256 JWS).
       This sandbox-only "signing simulation" stands in for signing with our own eIDAS QSeal.
       Production has no such endpoint.
    2. app token -> POST {base}/v1/payments/initiate with that JWS as the body, plus headers
       customerDevice, customerIP, customerSessionId, loginTimeStamp.
       -> {"authCodeNeeded": true, "payment": {"paymentId": ..., "charges": [...]}}
    3. authorize_url with paymentid=<paymentId>
execute_payment:
    code -> user token -> POST {base}/v1/payments/{paymentId}/execute
    -> {"code": "CPLT", "refNumber": ...}
get_payment_status:
    GET {base}/v2/payments/{paymentId}/status -> COMPLETED | REJECTED | PENDING |
    AUTHORIZATION NEEDED (execute returns "CPLT"; mapping UNVERIFIED)

B2B bulk payments ("1bank B2B APIs")
------------------------------------
submit_bulk_payment:
    POST /v1/massPayments (status: GET /v1/massPayments). For payroll-style batches from one
    account, use POST /v1/payments/groupPayments instead.
    - The request body is NOT documented on the public pages. Read it from the Swagger page
      (product b2b-apis-alias/api/491) once logged in.
    - The B2B sandbox base URL is UNVERIFIED.
    - Signing: the portal says B2B batches are approved by a signatory in 1bank web banking
      ("Pending for Authorization" page), not through an API call. No B2B signing simulation
      is documented. B2B access needs a banker application form plus a signing certificate.
      For a live, fully completed sandbox payment, use the PSD2 flow above (one payment per
      supplier) unless the organisers provide B2B sandbox access.
"""

from datetime import date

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

_TODO = "BocSandboxClient is a stub; set MOCK_MODE=true or implement this call."


class BocSandboxClient(BankClient):
    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        sign_url: str,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.sign_url = sign_url

    async def create_consent(self, redirect_uri: str) -> ConsentRequest:
        """App token -> POST /subscriptions -> authorize URL with subscriptionid."""
        raise NotImplementedError(_TODO)

    async def complete_consent(self, subscription_id: str, auth_code: str) -> Consent:
        """code -> user token -> GET subscription -> PATCH with selectedAccounts -> ACTV."""
        raise NotImplementedError(_TODO)

    async def get_consent(self, subscription_id: str) -> Consent:
        """GET /subscriptions/{subscriptionId}."""
        raise NotImplementedError(_TODO)

    async def revoke_consent(self, subscription_id: str) -> None:
        """DELETE /subscriptions/{subscriptionId}."""
        raise NotImplementedError(_TODO)

    async def list_accounts(self, subscription_id: str) -> list[Account]:
        """GET /accounts with header subscriptionId."""
        raise NotImplementedError(_TODO)

    async def get_balance(self, subscription_id: str, account_id: str) -> Balance:
        """GET /accounts/{accountId}/balance; pick AVAILABLE and CURRENT from balances[]."""
        raise NotImplementedError(_TODO)

    async def list_transactions(
        self,
        subscription_id: str,
        account_id: str,
        start: date,
        end: date,
        max_count: int | None = None,
    ) -> list[Transaction]:
        """GET /accounts/{accountId}/statement?startDate&endDate&maxCount (dd/mm/yyyy)."""
        raise NotImplementedError(_TODO)

    async def initiate_payment(
        self, payment: PaymentRequest, redirect_uri: str
    ) -> PaymentInitiation:
        """Sandbox sign -> POST /payments/initiate -> authorize URL with paymentid."""
        raise NotImplementedError(_TODO)

    async def execute_payment(self, payment_id: str, auth_code: str) -> PaymentResult:
        """code -> user token -> POST /payments/{paymentId}/execute."""
        raise NotImplementedError(_TODO)

    async def get_payment_status(self, payment_id: str) -> PaymentResult:
        """GET /payments/{paymentId}/status."""
        raise NotImplementedError(_TODO)

    async def submit_bulk_payment(self, payments: list[PaymentRequest]) -> BulkPaymentResult:
        """B2B POST /v1/massPayments (body schema not yet known; see module docstring)."""
        raise NotImplementedError(_TODO)
