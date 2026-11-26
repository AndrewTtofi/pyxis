# Bank of Cyprus APIs: what the portal says

Summary of the public pages on developer.bankofcyprus.com, read on 2026-11-26. The portal gives
**sample requests, not schemas**. Treat everything here as a starting point. Once a call works
in the sandbox, record the real request/response in [`api-notes.md`](api-notes.md).

Pages read: `/psd2-apis`, `/docs/how-to-access-and-call-our-apis`, `/docs/how-to-test-our-apis`,
`/b2b-apis`, `/b2b-apis/b2b-apis-subscription-plan`, the AIS/PIS plan pages, `/docs/how-to-register-to-api-store`.
Not read yet: the Swagger product pages (`/product/...`), which need a login, and the
"Sandbox samples" Postman zip linked from "How to test our APIs".

## Base URLs

| What | URL |
| --- | --- |
| PSD2 sandbox | `https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/psd2` |
| Sandbox payment signer | `https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/jwssignverifyapi/sign` |
| PSD2 production (needs eIDAS QWAC) | `https://apis-secure.bankofcyprus.com/df-boc-org-prd/prod/psd2/v2` |
| B2B production | `https://apis.bankofcyprus.com/df-boc-org-prd/prod/psd2` |
| B2B sandbox | **not stated** |

⚠️ The sandbox samples use `/v1/...`, but the catalogue lists `/v2/...`. Try v1 first.

## OAuth2

1. **App token:** `POST {base}/oauth2/token` (form-encoded) with `grant_type=client_credentials`,
   `client_id`, `client_secret`, `scope=TPPOAuth2Security`.
2. **User consent:** redirect the browser to `GET {base}/oauth2/authorize?response_type=code&redirect_uri=…&scope=UserOAuth2Security&client_id=…&subscriptionid=<id>`
   (use `&paymentid=<id>` for a payment). The bank redirects back with `?code=…`.
3. **User token:** `POST {base}/oauth2/token` with `grant_type=authorization_code`, `code`, `client_id`, `client_secret`,
   `scope=UserOAuth2Security`.

Tokens: `expires_in: 3600`, although the page also says "a few minutes". A subscription is valid for 180 days.
`redirect_uri` must match the one registered on the app.

## Headers (from the samples)

`Authorization: Bearer …`, `Content-Type: application/json`, `journeyId: <uuid>`, `timeStamp: …`.
Account calls also send `subscriptionId: <id>`. Payment initiate also sends `customerDevice`, `customerIP`,
`customerSessionId`, `loginTimeStamp`. Casing varies between samples.

## Account information

| Step | Call |
| --- | --- |
| Create consent | `POST /v1/subscriptions` with `{"accounts": {"transactionHistory": true, "balance": true, "details": true, "checkFundsAvailability": true}, "payments": {"limit": …, "currency": "EUR", "amount": …}}` → `subscriptionId`, `status: PENDING` |
| User approves | authorize URL with `subscriptionid` |
| Activate | user token → `GET /v1/subscriptions/{id}` → `PATCH` the same path with `status: "INPROGRESS"` and `selectedAccounts: [{accountId}]` → `status: "ACTV"` |
| Accounts | `GET /v1/accounts` |
| Balance | `GET /v1/accounts/{accountId}/balance` → `balances: [{amount, balanceType: AVAILABLE\|CURRENT}]` |
| Statement | `GET /v1/accounts/{accountId}/statement?startDate=dd/mm/yyyy&endDate=dd/mm/yyyy&maxCount=N` → `transaction: [{id, dcInd, transactionAmount{amount,currency}, description, postingDate, valueDate, transactionType}]` |
| Revoke | `DELETE /v2/subscriptions/{id}` |

## Single payment (PSD2, completes live in the sandbox)

1. **Sign (sandbox only):** `POST {signer}` with header `tppId: singpaymentdata` and body
   `{"debtor": {bankId, accountId}, "creditor": {bankId, accountId}, "transactionAmount": {amount, currency}, "paymentDetails": …}`
   → JWS `{"payload", "signatures": [...]}`. This is the "signing simulation". In production the app signs with its own QSeal certificate.
2. **Initiate:** app token → `POST /v1/payments/initiate` with the JWS as the body → `{authCodeNeeded, payment: {paymentId, charges}}`.
3. **User approves:** authorize URL with `paymentid`.
4. **Execute:** user token → `POST /v1/payments/{paymentId}/execute` → `{"code": "CPLT", "refNumber": …}`.
5. **Status:** `GET /v2/payments/{paymentId}/status` → `COMPLETED | REJECTED | PENDING | AUTHORIZATION NEEDED`.

## B2B bulk payments ("1bank B2B APIs")

- `POST /v1/massPayments` (any transfer type), `GET /v1/massPayments` (status),
  `POST /v1/payments/groupPayments` (payroll-style, one debit on the statement).
- Same subscription/accounts endpoints as PSD2, under the B2B product.
- **The request body is not on the public pages.** Read it on the Swagger page (product `b2b-apis-alias/api/491`).
- **Approval happens in 1bank web banking** (the "Pending for Authorization" page, by a signatory), not by API.
  No B2B signing simulation is documented. B2B onboarding goes through a banker application form plus a signing certificate.

## Sandbox test data

The consent login (username/passcode) is in section 3 of "How to test our APIs". Don't commit it.
The same page links the sandbox signing key/cert PEMs and a Postman collection.

## Open questions for the BoC mentors at the event

1. Do hackathon teams get B2B sandbox access? If so, what is the base URL, and how is a mass payment approved in the sandbox?
2. Should the sandbox be called with v1 or v2 paths?
3. What is the `timeStamp` header format?
4. What are the rate limits for the sandbox plan?
