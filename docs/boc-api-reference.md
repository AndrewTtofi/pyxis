# Bank of Cyprus APIs: what the portal says

Summary of the public pages on developer.bankofcyprus.com, read on 2026-11-26. The portal gives
**sample requests, not schemas**. Treat everything here as a starting point. Once a call works
in the sandbox, record the real request/response in [`api-notes.md`](api-notes.md).

> **Verified live on 2026-11-27.** The whole flow works in the sandbox: app token, subscription,
> browser consent, PATCH to `ACTV`, accounts, balance, statement, signer, `POST /v1/massPayments`
> and the mass-payment status. The real requests and responses are in [`api-notes.md`](api-notes.md).
> Corrections to the portal pages:
> - **Authorize URL:** the `redirect_uri` must be raw, not percent-encoded, and `state` must
>   come before `subscriptionid`/`paymentid`. Any other shape returns `?error=badstate` after consent.
> - **Account reads:** without the user-session headers `loginTimeStamp`, `customerIP`,
>   `customerDevice` and `customerSessionId` (all four), the sandbox allows only 4 calls per
>   subscription and endpoint (HTTP 400, errorCode 037).
> - **Subscriptions** last 90 days, not 180.
> - **B2B mass payments** work on the PSD2 sandbox base URL with the app token. The response is
>   200 with an empty body, and `GET /v1/massPayments?filename=` returns `PDNG` per payment.
> - v1 paths work. `timeStamp` takes Unix epoch seconds.
> - **Also live (2026-11-27):** the funds check (`POST /v1/payments/fundAvailability`), utility billers
>   and bill payments (a mass-payment row with `companyCode`), standing orders and payroll group payments
>   (both need the body signed by the sandbox signer, or the gateway answers 500), cancelling a pending
>   B2B payment, and loan fields on the account. See `api-notes.md`, "More operations".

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
| B2B sandbox | same as the PSD2 sandbox (`/v1/massPayments` works there, verified 2026-11-27) |

The sandbox samples use `/v1/...` and the catalogue lists `/v2/...`. **v1 works** (verified).

## OAuth2

1. **App token:** `POST {base}/oauth2/token` (form-encoded) with `grant_type=client_credentials`,
   `client_id`, `client_secret`, `scope=TPPOAuth2Security`.
2. **User consent:** redirect the browser to `GET {base}/oauth2/authorize?response_type=code&redirect_uri=<raw, not encoded>&scope=UserOAuth2Security&client_id=…&state=…&subscriptionid=<id>`
   (use `&paymentid=<id>` for a payment). Keep exactly this order and the unencoded redirect URI,
   or the gateway answers `?error=badstate`. The bank redirects back with `?code=…&state=…`.
3. **User token:** `POST {base}/oauth2/token` with `grant_type=authorization_code`, `code`, `client_id`, `client_secret`,
   `scope=UserOAuth2Security`.

Tokens: `expires_in: 3600`, although the page also says "a few minutes". The portal says a subscription is valid for 180 days.
The sandbox gave 90 (`duration.endDate`).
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
- The request body is in BoC's Postman collection ("SignRequest-MassPayment"), and it's what
  `BocSandboxClient.submit_bulk_payment` sends. The sandbox signer signs it, with or without the `tppId` header.
- **Approval happens in 1bank web banking** (the "Pending for Authorization" page, by a signatory), not by API.
  In the sandbox the batch stays `PDNG`. B2B onboarding in production goes through a banker application form
  plus a signing certificate.

## Sandbox test data

The consent login is in section 3 of "How to test our APIs". It's a public test user that is the
same for every team: username `999999`, passcode `112233`, and any OTP. The consent page lists 6 test accounts
(351012345671 CURRENT, 351092345672 CARD, 351012345673 SAVINGS, 351012345674 30d NOTICE,
351012345675 Loan, 351092345676 Fixed Deposit), about EUR 50,000 each. The statement on 351012345671
has 11 credits from Feb to May 2020 and nothing recent. The same page links the sandbox signing key/cert PEMs
and a Postman collection.

## Open questions for the BoC mentors at the event

1. ~~Do hackathon teams get B2B sandbox access?~~ Yes: `/v1/massPayments` works on the PSD2 sandbox base URL.
   Still open: can a mass payment be approved in the sandbox (it stays `PDNG`)?
2. ~~v1 or v2?~~ v1 works.
3. ~~`timeStamp` format?~~ Epoch seconds work.
4. What are the rate limits for the sandbox plan, beyond the PSD2 4-a-day rule for unattended account reads?
