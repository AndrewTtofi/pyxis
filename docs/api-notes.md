# API notes

Every real sandbox request/response that works goes here, so the team can reuse it.
Redact tokens, client secrets and account numbers before committing.

The sandbox account numbers below (`3510…`) are BoC's public test data, the same for every
team. Subscription and payment ids are shortened. The full responses are recorded as test fixtures in
[`api/tests/fixtures/boc/live/`](../api/tests/fixtures/boc/live), which `api/tests/test_boc_live.py`
replays offline.

## Bank of Cyprus sandbox: the full flow, live on 2026-11-27

`{base}` = `https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/psd2`.
Every call sends `journeyId: <uuid>` and `timeStamp: <unix epoch seconds>`. Epoch seconds work.
Everything below ran from `api/` through `BocSandboxClient`, and from the app itself
(`MOCK_MODE=false`, `BOC_STORY=overlay`, then `BOC_STORY=off`).

| # | Step | Result |
| --- | --- | --- |
| 1 | App token | ✅ 200 |
| 2 | `POST /v1/subscriptions` | ✅ 201 `PENDING` |
| 3 | User consent in the browser (sandbox login 999999 / 112233) | ✅ after fixing the authorize URL (see gotcha 1) |
| 4 | Code → user token | ✅ 200 |
| 5 | `GET` + `PATCH /v1/subscriptions/{id}` | ✅ 200 `ACTV` |
| 6 | `GET /v1/accounts`, `/accounts/{id}`, `/balance`, `/statement` | ✅ 200, needs the user-present headers (gotcha 2) |
| 7 | Signer (mass payment body) | ✅ 200 JWS |
| 8 | `POST /v1/massPayments` | ✅ 200, empty body |
| 9 | `GET /v1/massPayments?filename=…` | ✅ 200, one `PDNG` status per payment |

Not run: the single PSD2 payment (`/v1/payments/initiate` → approve → `/execute`). The client
has it, but Pyxis doesn't use it. The supplier run is the B2B mass payment. Nothing on the API
approves a mass payment. In real 1bank a signatory does it, so the sandbox status stays `PDNG`.

### BoC PSD2: app token

- **Request:**
  ```http
  POST {base}/oauth2/token
  Content-Type: application/x-www-form-urlencoded

  grant_type=client_credentials&client_id=<id>&client_secret=<secret>&scope=TPPOAuth2Security
  ```
- **Response (200):**
  ```json
  { "token_type": "Bearer", "access_token": "<redacted>", "expires_in": 3600,
    "consented_on": 1795793933, "scope": "TPPOAuth2Security" }
  ```

### BoC PSD2: create subscription (consent)

- **Request:** app token, plus `originUserId: 999999` (the value from BoC's Postman environment)
  ```http
  POST {base}/v1/subscriptions
  ```
  ```json
  { "accounts": { "transactionHistory": true, "balance": true, "details": true,
                  "checkFundsAvailability": true },
    "payments": { "limit": 100, "currency": "EUR", "amount": 50000 } }
  ```
- **Response (201):**
  ```json
  { "duration": { "startDate": "27/11/2026", "endDate": "25/02/2027" },
    "subscriptionId": "Subid000001-17957…", "status": "PENDING",
    "accounts": { "transactionHistory": true, "balance": true, "details": true,
                  "checkFundsAvailability": true },
    "payments": { "limit": 100, "currency": "EUR", "amount": 50000 } }
  ```
- **Gotchas:** the subscription lasts **90 days** (`endDate`), not the 180 days that the portal states.

### BoC PSD2: user consent (browser)

- **Authorize URL:** the exact form, with query parameters in this order and the redirect URI **not** percent-encoded:
  ```
  {base}/oauth2/authorize?response_type=code&redirect_uri=http://localhost:3000/callback/boc&scope=UserOAuth2Security&client_id=<id>&state=<state>&subscriptionid=Subid000001-17957…
  ```
- The gateway redirects to `https://sandbox.bankofcyprus.com/sandbox/login`. Log in with the portal test user
  (**username `999999`, passcode `112233`**, from "How to test our APIs", section 3). The next page is
  "Consent". It lists six test accounts (351012345671 ANDREAS MICHAEL CURRENT, 351092345672 CARD,
  351012345673 SAVINGS, 351012345674 30d NOTICE, 351012345675 Loan, 351092345676 Fixed Deposit).
  Tick the accounts, click **Submit**, type any OTP (we used `123456`; the field isn't even
  submitted), and click **Confirm**.
- **Redirect:** `http://localhost:3000/callback/boc?code=<110 chars>&state=<state>`. The `state` comes back unchanged.
- **Gotcha 1 (`?error=badstate`):** after Confirm, BoC's login app rebuilds the authorize URL as
  `response_type, redirect_uri (raw), scope, client_id, state, subscriptionid` plus its own `rstate`.
  The gateway rejects it with `?error=badstate` unless our original query string matched that
  shape. Both a percent-encoded `redirect_uri` (`http%3A%2F%2F…`) and `state` placed after
  `subscriptionid` failed. The working shape is above, and `BocSandboxClient._authorize_url`
  builds it that way.
- Automating this step with Playwright works (headless Chromium, the selectors are `#username`,
  `#password`, `input[name="accounts[i].selected"]`, `#submitBtn`, `#otp input`, `#confirmBtn`).
  The app doesn't need that, because the owner does this step in the browser.

### BoC PSD2: code → user token, activate subscription

- **Request:** form `grant_type=authorization_code&scope=UserOAuth2Security&code=<code>&client_id&client_secret`
  → 200 `{ "token_type": "Bearer", "access_token": "<redacted>", "expires_in": 3600, "scope": "UserOAuth2Security" }`.
- `GET {base}/v1/subscriptions/{id}` with the **app** token → 200. It returns a list:
  ```json
  [{ "subscriptionId": "Subid000001-17957…", "status": "INPROGRESS", "description": "SUBSCRIPTION",
     "selectedAccounts": [{ "accountId": "351012345671" }],
     "accounts": { "transactionHistory": true, "balance": true, "details": true, "checkFundsAvailability": true },
     "payments": { "limit": 100, "currency": "EUR", "amount": 50000 }, "expirationDate": "25/02/2027" }]
  ```
- `PATCH {base}/v1/subscriptions/{id}` with the **user** token, sending that object with `"status": "INPROGRESS"` → 200:
  ```json
  { "subscriptionId": "Subid000001-17957…", "status": "ACTV", "description": "SUBSCRIPTION",
    "selectedAccounts": [{ "accountId": "351012345671" }], "accounts": { … }, "payments": { … },
    "duration": { "startDate": "27/11/2026", "endDate": "25/02/2027" } }
  ```

### BoC PSD2: accounts, balance, statement

All three use the app token, `subscriptionId: <id>` and the four user-present headers (gotcha 2).

- `GET {base}/v1/accounts` → 200
  ```json
  [{ "bankId": "BCYPCY2N", "accountId": "351012345671", "accountAlias": "ANDREAS", "accountType": "CURRENT",
     "accountName": "ANDREAS MICHAEL", "IBAN": "CY11002003510000000012345671", "currency": "EUR",
     "infoTimeStamp": "1511779237" }]
  ```
- `GET {base}/v1/accounts/351012345671` and `…/balance` → 200, the same object plus
  `"balances": [{ "amount": 50000, "balanceType": "AVAILABLE" }, { "amount": 50000, "balanceType": "CURRENT" }]`
  (EUR 50,000; the other test accounts hold about the same).
- `GET {base}/v1/accounts/351012345671/statement?startDate=01/01/2015&endDate=27/11/2026&maxCount=0` → 200
  ```json
  { "account": { …as above… },
    "transaction": [{ "id": "5ef492ae75fffaa9343c876c", "dcInd": "CREDIT",
                      "transactionAmount": { "amount": 10.11, "currency": "EUR" },
                      "description": "Transfer Description", "postingDate": "27/02/2020",
                      "valueDate": "27/02/2020", "transactionType": "PAYMENT" }, … ] }
  ```
  The statement has only 11 transactions, all `CREDIT`, between Feb and May 2020. A window over the last 6 months returns `"transaction": []`.
  So the sandbox can't tell a cash-flow story on its own, which is why the app has `BOC_STORY=overlay`.
- **Gotcha 2 (the PSD2 four-a-day rule):** the fifth call to the same endpoint on a subscription fails:
  ```json
  { "fatalError": true, "error": { "code": "400", "severity": "error", "description": "Bad Request",
    "additionalDetails": [{ "errorCode": "037", "severity": "error", "status": "Bad Request",
    "description": "The subscriptionId: Subid… has reached the max number of requests on API GET /psd2accounts/v1/accounts/351012345671/statement without the user participation." }] } }
  ```
  It works again once the call carries **all four** of `loginTimeStamp: <epoch>`, `customerIP`,
  `customerDevice` and `customerSessionId`. Any one of them alone, or two or three, still fails.
  The client sends the four headers on every account read and caches responses for
  `BOC_AIS_CACHE_S` (300 s), so a page load doesn't repeat the same call.

### BoC B2B: sign the mass payment (sandbox signer)

- **Request:** no auth. The Postman sample sends no `tppId`; we send `tppId: singpaymentdata` and `env: Sandbox`, and both work.
  ```http
  POST https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/jwssignverifyapi/sign
  ```
  ```json
  { "filename": "PYXIS1795794533", "numberOfTransactions": 2,
    "massPayments": [
      { "debtor": { "bankId": "BCYPCY2N", "accountId": "351012345671" },
        "massPaymentCreditor": { "bankId": "BCYPCY2N", "accountId": "CY17002001280000001200527600" },
        "chargesPaidBy": "DEBTOR",
        "chargesAccount": { "bankId": "BCYPCY2N", "accountId": "351012345671" },
        "amount": { "amount": 1840.0, "currency": "EUR" },
        "description": { "line1": "Pentadaktylos Flour Mills Ltd", "line2": "BILL-F1 flour", "line3": "", "line4": "" },
        "endToEndId": "BILL-F1", "executionDate": "03/12/2026", "valueDate": "03/12/2026" },
      { …creditor HEBACY2N / CY21005001110000000412345601, 960.0 EUR, 05/12/2026… } ] }
  ```
- **Response (200):** `{ "payload": "<base64url of the body>", "signatures": [{ "protected": "eyJhbGciOiJSUzI1NiJ9", "signature": "…" }] }`

### BoC B2B: submit the mass payment

- **Request:** app token, `subscriptionId: <active subscription>`, `originUserId: 999999`, `lang: en`, with the signer's JWS as the body
  ```http
  POST {base}/v1/massPayments
  ```
- **Response:** **200 with an empty body**. The Postman test expects 201.
- **Gotchas:** creditor IBANs at other banks (`HEBACY2N`), future execution dates, and a batch total
  above the sandbox balance are all accepted. The client reads the outcome straight after with:

### BoC B2B: mass payment status

- `GET {base}/v1/massPayments?filename=PYXIS1795794533` (same headers) → 200
  ```json
  { "numberOfTransactions": 2, "numberOfValidPayments": 2, "numberOfInvalidPayments": 0,
    "totalAmountOfValidPayments": "2800",
    "massPaymentStatus": [
      { "massPayment": { "debtor": { … }, "massPaymentCreditor": { "bankId": "BCYPCY2N", "accountId": "CY17002001280000001200527600" },
                         "paymentId": "36d35304-…", "amount": { "amount": 1840, "currency": "EUR" },
                         "endToEndId": "BILL-F1", "executionDate": "03/12/2026", … },
        "status": { "code": "PDNG", "description": ["SUCESS"] } }, … ] }
  ```
  `PDNG` = pending authorisation in 1bank. Pyxis stores the bank's `paymentId`s and the valid/invalid
  counts in the proposal result (`bank_payment_ids`, `valid_count`, `invalid_count`, `raw_status: "PDNG"`).
  If every payment is invalid, the proposal fails and no bill is marked paid.

### The six sandbox accounts, read on 29 Nov

Is any test account good enough to show as a real business? **No.** New consent with the test user 999999, all six
accounts ticked, then `GET /v1/accounts`, `/v1/accounts/{id}`, `/balance` and `/statement?startDate=01/01/2000&endDate=29/11/2026&maxCount=0`
for each (all 200):

| Account | Type | Owner | Balance (EUR) | Statement |
| --- | --- | --- | --- | --- |
| 351012345671 | CURRENT | ANDREAS MICHAEL | 50,000 | 11 credits Feb–May 2020 + 67 rows from our own rehearsal payments (27–28 Nov) |
| 351092345672 | CARD | DEMETRIS KOSTA | 50,000 | 10 credits, Feb–May 2020 |
| 351012345673 | SAVINGS | GEORGE ANDREOU | 50,150 | 10 credits, Feb–May 2020 |
| 351012345674 | 30d NOTICE | CHRISTOS SAVVA | 49,850 | 9 credits, Feb–May 2020 |
| 351012345675 | Loan | ANDREAS MICHAEL | 50,000 | 10 credits, Feb–May 2020 |
| 351092345676 | Fixed Deposit | DEMETRIS KOSTA | 50,000 | 10 credits, Feb–May 2020 |

- The 2020 rows are the same fixture on every account: `dcInd: CREDIT`, `transactionType: PAYMENT`,
  description "Transfer Description", amounts €1.42 to €3,000.40. No debits, no counterparties.
- The payments Pyxis sent (mass payments, group payments, standing orders) do show up on the current account's
  statement within the same day, but only as `{id, transactionAmount, postingDate, valueDate}`: no direction, no
  description. They add up to about €66,700 and **the balance stays at €50,000**.
- `GET /v1/accounts/{id}` adds only `balances`; the loan schedule fields need the loan account (B7 below).

So `BOC_STORY=overlay` stays the stage setting: the real account and calls, with Maria's history on top.

### Pyxis end to end on the sandbox (2026-11-27)

API run locally with `MOCK_MODE=false BOC_STORY=overlay` and its own database. (Recorded before the demo story
was retuned to a profitable bakery with a timing-only dip. The story figures the overlay now shows are a balance
of EUR 11,000, the lowest point −EUR 4,607.13 on 2027-02-12, a batch of 3 supplier bills of EUR 2,155 and an
EUR 8,000 payroll; the bank calls and responses below are unchanged.)

1. `POST /bank/connect` → authorize URL (shape above) → sandbox login + consent (all 6 accounts ticked)
   → `POST /bank/callback {code, state}` → `{"connected": true, "status": "active", "account_count": 6, "story": "overlay"}`.
2. `GET /bank/accounts` → 351012345671 "ANDREAS MICHAEL" CURRENT only (the overlay hides the
   other test accounts), balance EUR 15,340 (the demo story's figure on the real account).
3. `GET /forecast` → `today 2026-11-27`, lowest **−EUR 8,897.22 on 2027-02-12**, the demo story unchanged.
4. `POST /agents/run` → 5 proposals. Approving "Pay 3 supplier bills (EUR 2,815) in one Bank of Cyprus batch"
   → signer + `POST /v1/massPayments` + status → `executed`, `raw_status: "PDNG"`, 3 bank payment ids,
   `valid_count: 3`.

With `BOC_STORY=off`, the same consent shows the sandbox's own data. The current account opens
at EUR 50,000, nothing is due, the forecast has no gap, and every page answers 200. Without
Jinius credentials, invoices and bills are empty.

## More operations, live on 2026-11-27 (B1-B7 in `docs/ideas.md`)

Request and response shapes come from the public Swagger specs embedded on the sandbox portal
(PSD2 Payments API: `sandbox.bankofcyprus.com/product/psd2-sb-aisp-pisp-alias/api/1860`, B2B
Payments: `/product/b2b-sb-apis-alias/api/1863`). Every call below ran against the sandbox, first
from a script through `BocSandboxClient`, then from the app itself (`MOCK_MODE=false
BOC_STORY=overlay`, own database, consent with the test user 999999/112233). The responses are
replayed offline by `api/tests/test_boc_live.py` (fixtures in `api/tests/fixtures/boc/live/`).

| # | Operation | Result | Pyxis |
| --- | --- | --- | --- |
| 1 | `POST /v1/payments/fundAvailability` | ✅ 200 empty = covered; 400 errorCode 011 = not | B3 funds check before every payment |
| 2 | `GET /v1/payments/utilityBillCompanies` | ✅ 200, 24 billers (needs `subscriptionId`) | B2 biller list |
| 3 | `POST /v1/massPayments` with `companyCode` + bill number | ✅ 200 empty, status `PDNG` | B2 bill payments (business and household) |
| 4 | `POST /v1/payments/standingOrder/initiate` (signed) | ✅ 200 `authCodeNeeded`, `PDNG` | B1 goal standing orders |
| 5 | `POST /v1/payments/groupPayments` (signed) | ✅ 200 `CPLT` | B4 payroll |
| 6 | `DELETE /v1/b2bPayments/{paymentId}` | ✅ 200 empty; the row's status turns `RJCT` | B5 hold a pending batch |
| 7 | `GET /v1/accounts/{loanAccountId}` | ✅ 200 with loan schedule fields | B7 loan facts |

### Funds check

- **Request:** app token, `subscriptionId`, the four user-present headers (as for account reads)
  ```http
  POST {base}/v1/payments/fundAvailability
  ```
  ```json
  { "bankId": "BCYPCY2N", "accountId": "351012345671", "transaction": { "amount": 1200.0, "currency": "EUR" } }
  ```
- **Response:** **200 with an empty body** when the account covers it. Above the available balance:
  ```json
  { "fatalError": true, "error": { "code": "400", "severity": "error", "description": "Bad Request",
    "additionalDetails": [{ "errorCode": "011", "severity": "error", "status": "Bad Request",
    "description": ": Transaction Amount is greater than available balance for  account : 351012345671" }] } }
  ```
- So the funds check **is in the sandbox** (inside PSD2 Payments), not only in production's PIIS
  product. With the overlay, Pyxis asks the bank (real call) and also checks the story's balance
  (EUR 15,340), since that's the figure on screen: EUR 1,000 → yes; EUR 20,000 → "Not sent: the
  account can't cover this payment of €20,000 right now (available: €15,340)". It also checks the
  forecast: the projected balance must stay at or above zero for 7 days after the payment date.

### Utility billers and a bill payment

- `GET {base}/v1/payments/utilityBillCompanies` with app token, `subscriptionId` and `originUserId`
  → `{"utilityCompanies": [{"companyName": "Electricity Authority", "companyCode": "19",
  "amountCheckDigit": false, "accountCheckDigit": true}, …]}`. 24 billers, among them CYTA (18),
  EPIC (21), Cablenet (1), Nicosia Water Board (17), Nicosia Municipality (16), Nicosia Sewerage
  Board (33), the Tax Department (90). Without `subscriptionId`: 400 "subscriptionId: must not be
  null". The B2B twin `GET /v1/utilityBillCompanies` returns the same list.
- **Paying one** needs no user redirect if it goes as a B2B mass-payment row: the creditor carries
  the biller code and the bill number is the `accountId`. Signed, posted and read back exactly like
  the supplier run:
  ```json
  { "massPaymentCreditor": { "bankId": "BCYPCY2N", "accountId": "7012345678", "companyCode": "19",
                             "beneficiaryName": "Electricity Authority" },
    "amount": { "amount": 108.4, "currency": "EUR" }, "endToEndId": "util-19-2026-12-22",
    "executionDate": "22/12/2026", "valueDate": "22/12/2026", … }
  ```
  → 200 empty, then `GET /v1/massPayments?filename=` → `PDNG`, with `companyCode` echoed back.
  (The PSD2 single payment also takes creditor `utilityCompany` + `billNumber`, but needs the user's
  redirect approval per payment.) In the app: the business's water bill (EUR 92, Nicosia Water
  Board) and a household CYTA bill both went out as `PDNG` on their due dates.

### Standing order

- The plain JSON body returns **HTTP 500** ("apicoa500 Internal Error"). Signed with the sandbox
  signer (like a single payment), it works:
  ```http
  POST {base}/v1/payments/standingOrder/initiate
  subscriptionId, lang: en, loginTimeStamp, customerDevice, customerIp, customerSessionId
  ```
  ```json
  { "frequency": "MONTHLY",
    "debtor": { "bankId": "BCYPCY2N", "accountId": "351012345671" },
    "creditor": { "bankId": "BCYPCY2N", "accountId": "351012345673", "name": "Savings goal" },
    "recurringAmount": { "amount": 150.0, "currency": "EUR" },
    "startDate": "01/12/2026", "lastPaymentDate": "01/07/2027",
    "description": "Pyxis goal: Summer in Crete", "referenceId": "PYXISGOAL1" }
  ```
  → 200
  ```json
  { "authCodeNeeded": true,
    "standingOrder": { "refNumber": "PYXISGOAL1", "frequency": "MONTHLY", "paymentId": "da6cebbd-…",
      "status": { "code": "PDNG" }, "recurringAmount": { "amount": 150, "currency": "EUR" },
      "startDate": "01/12/2026", "lastPaymentDate": "01/07/2027", "transType": "STANDING_ORDER", … },
    "referenceId": "PYXISGOAL1" }
  ```
  `authCodeNeeded`: the owner confirms it at the bank (not automated here). The goal card shows
  "Waiting for your approval in 1bank" with the bank reference. Note the response key is
  `standingOrder`, not the spec's `getstandingOrder`.

### Payroll (group payment)

- Plain body → HTTP 500 ("Invalid"). Signed:
  ```http
  POST {base}/v1/payments/groupPayments      (app token, subscriptionId, originUserId, lang)
  ```
  ```json
  { "filename": "PYXISPAY1795797428", "endToEndId": "PAYROLL-PROBE", "numberOfTransactions": 2,
    "totalAmount": "2500", "type": "PAYROLL", "executionDate": "18/12/2026",
    "debtor": { "bankId": "BCYPCY2N", "accountId": "351012345671" },
    "companyInfo": { "identification": "CY10000000X", "name": "Maria's Bakery" },
    "groupPayments": [ { "groupPaymentCreditor": { "bankId": "BCYPCY2N", "accountId": "CY11…5671",
                         "beneficiaryName": "Eleni K." }, "amount": 1300.0,
                         "description": { "line1": "13th salary", "line2": "", "line3": "", "line4": "" } }, … ] }
  ```
  → 200 `{"paymentId": "9304fdd7-…", "status": {"code": "CPLT", "description": ["Completed"], "refNumber": "6521c3fe-…"}}`.
  `GET /v1/payments/groupPayments?filename=…` echoes it back with `"type": "GROUP_PAYMENT"` and
  today's date as `executionDate`. Unlike mass payments, it completes straight away in the sandbox.
  In the app: the November payroll (EUR 8,600, 6 people) → `CPLT`.

### Cancel a pending B2B payment

- `DELETE {base}/v1/b2bPayments/{paymentId}` (app token, `subscriptionId`, `originUserId`) →
  **200, empty body**. Reading the batch afterwards shows `"status": {"code": "RJCT"}` for that row.
  In the app: the supplier batch (3 payments, EUR 2,815, `PDNG`) was cancelled payment by payment
  and proposed again a week later.

### Loan facts on the account

- `GET {base}/v1/accounts/351012345675` (the test user's loan account, user-present headers) →
  ```json
  [{ "accountId": "351012345675", "accountType": "Loan", "accountName": "ANDREAS MICHAEL",
     "currency": "EUR", "maturityDate": "9/11/2019", "lastPaymentDate": "9/11/2019",
     "nextPaymentDate": "9/12/2018", "remainingInstallments": 6,
     "balances": [{ "amount": 50000, "balanceType": "AVAILABLE" }, { "amount": 50000, "balanceType": "CURRENT" }] }]
  ```
  No `interestRate` on this account (the spec lists it). Dates are `d/m/yyyy` without leading
  zeros; the test data is old (2018/2019). The overlay hides this account from the account list
  but `/banking/loans` and the lender pack read it.

## Jinius integration environment, live on 2026-11-28

`{base}` = `https://api.integration.platform.cy`. These calls ran from `api/` through
`JiniusApiClient` against our team's test legal entity, which was newly approved and has **no
documents yet**, so every list is empty. They were read-only, plus one validation-only remittance
call that moves no money. Then the app ran on a private port (`MOCK_MODE=false`, first
`JINIUS_STORY=overlay` and then `off`). Our summary of the API is in
[`jinius-api-reference.md`](jinius-api-reference.md). The response shapes we learned are replayed
offline by `api/tests/test_jinius_api.py`.

| # | Call | Result |
| --- | --- | --- |
| 1 | `POST /oauth/token` (client credentials) | ✅ 200, JWT, `expires_in` 300, no refresh token |
| 2 | `GET /v3/invoices/receivable?page=1&pageSize=5` | ✅ 200 `{"documents": [], "pageResponse": {"currentPage": 1, "totalPages": 1, "totalItems": 0}}` |
| 3 | `GET /v3/invoices/payable?page=1&pageSize=5` | ✅ 200, same shape, empty |
| 4 | `GET /v3/creditNotes/issued`, `/received` | ✅ 200, same shape, empty |
| 5 | `GET /v3/marketplace/shops` | ✅ 200 `{"shops": [], "pageResponse": null}` |
| 6 | `GET /v3/remittances/sent/payments`, `/received/payments` | ⚠️ **404** with `{"pageResponse": {...}, "payments": []}`: "empty" is a 404 |
| 7 | `GET /v3/remittances/processingIds?submissionDateFrom=2025-01-01` | ⚠️ **404** `{"remittanceProcessStatuses": []}` |
| 8 | `GET /v3/legalEntities/exists?VatNumber=…` (one field) | 400 `InvalidArgument`: "At least two the following fields must be provided" |
| 9 | `GET /v3/legalEntities/exists?VatNumber=…&TaxIdentificationNumber=…` (unknown) | 404 `NotFound`: "Could not find a legal entity with the provided taxation fields" |
| 10 | `GET /v3/legalEntities?VatNumber=…&TaxIdentificationNumber=…` (unknown) | 404, same message |
| 11 | `GET /v3/invoices/{random GUID}` | 404 `NotFound`: "Document not found - Document with Id=[…] not found - 295" |
| 12 | `GET /v3/invoices/00000000-0000-0000-0000-000000000000` | 400 "Empty Guid cannot be allowed" |
| 13 | `GET /v3/invoices/INV-0001` (not a GUID) | 403, empty body |
| 14 | `GET /v3/payments/{random GUID}` | 404 "Transactions with Ids […] could not be found - 1026" |
| 15 | `GET /v3/remittances/{random GUID}` | 404, empty body |
| 16 | `GET /v3/invoices/receivable?status=Bogus` | 400 " - Value: Bogus is not valid status type" |
| 17 | `GET /v3/invoices/receivable?orderBy=bogus&sortOrder=Asc` | 400 "Ordering cannot be performed on the provided field bogus" |
| 18 | `POST /v3/remittances/filevalidation` (a one-payment test file) | 400 "OneBank payments deactivated. Please configure or re-authorize your OneBank payment settings" (Payment Settings not linked yet) |

Each call took about 230–390 ms. No rate-limit or request-id headers came back.

### Jinius: token

```http
POST {base}/oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=<id>&client_secret=<secret>
```

```json
{ "access_token": "<redacted JWT>", "expires_in": 300, "refresh_expires_in": 0,
  "token_type": "Bearer", "not-before-policy": 0, "scope": "profile email" }
```

The JWT's claims include `legalEntity` (the entity's GUID), `client_id`, `azp`, `iss`, `exp`, and
others. That claim is how the API knows the calling entity, so no entity header is sent. Pyxis
renews the token 60 s before it expires.

### Jinius: a list call

```http
GET {base}/v3/invoices/receivable?page=1&pageSize=100
Authorization: Bearer <token>
Accept: application/json
```

```json
{ "documents": [], "pageResponse": { "currentPage": 1, "totalPages": 1, "totalItems": 0 } }
```

### Jinius: remittance file validation (no payment)

```http
POST {base}/v3/remittances/filevalidation
Authorization: Bearer <token>
Content-Type: multipart/form-data; boundary=…

file=@20261201_PYXISTEST0001_PX.json (application/json)   remittanceExecutionMethod=Mass
```

```json
{ "StatusCode": "InvalidArgument",
  "Detail": "OneBank payments deactivated. Please configure or re-authorize your OneBank payment settings" }
```

### Pyxis end to end on Jinius (private port, 2026-11-28)

- `MOCK_MODE=false BOC_STORY=overlay JINIUS_STORY=overlay`: `GET /integrations` returns
  `"jinius": "overlay"`. `GET /ledger` returns 200 with the demo story's receivables (EUR 9,150, 9
  invoices), and the live Jinius list calls were made alongside.
- `MOCK_MODE=false BOC_STORY=off JINIUS_STORY=off`: `"jinius": "live"`, and `GET /ledger` returns
  200 with `"source": "jinius"` and empty receivables and payables (the entity's real state).

Not run yet: invoice creation between two test entities, `markAsPaid`, a real remittance
submission, and marketplace orders. Each of these needs a second registered entity, the 1bank
Payment Settings, or a shop.
