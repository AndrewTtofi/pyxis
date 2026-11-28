# Jinius Integrations API: our reference

This is our own summary of the Jinius Integrations API (v3) that the organisers shared on
2026-11-28 (the technical guide v1.0.47, the OpenAPI file and the Postman collection dated
07/10/2026). Those documents are proprietary, so they are **not** in this repo. This page says what
Pyxis needs from them, in our words, and adds what we saw live on the integration environment
(marked **live**). How to get credentials: [`jinius-setup.md`](jinius-setup.md). The live calls we
recorded are in [`api-notes.md`](api-notes.md#jinius-integration-environment-live-on-2026-11-28).

Code: `api/app/integrations/jinius/` (`api_client.py` is the HTTP client, `parsing.py` maps
payloads, `composite.py` combines the real API, the mock gateway and the demo story,
`remittance.py` handles the supplier batch). Tests: `api/tests/test_jinius_api.py` (no network).

## 1. Environments

| Environment | API base URL | Web portal | Notes |
| --- | --- | --- | --- |
| Integration (test) | `https://api.integration.platform.cy` | `https://b2b.integration.platform.cy` | Self sign-up, then Jinius approves the legal entity. All Pyxis work uses this one |
| Production | `https://api.<env>.platform.cy` pattern; the exact host is **not given** | `business.jinius.com.cy` | Needs an Enterprise-plan entity (API access) |

There is no versioned host. The version is in the path (`/v3/...`). Every response is JSON
(`application/json; charset=utf-8`). Some errors come back as plain text (see §4).

## 2. Authentication

- **Flow:** OAuth 2.0 client credentials. Each legal entity creates a client id and secret on its
  *Settings → Developer* page (see `jinius-setup.md`).
- **Token request:** `POST {base}/oauth/token`, form-encoded
  (`application/x-www-form-urlencoded`) with `grant_type=client_credentials`, `client_id` and
  `client_secret`. There's no scope parameter.
- **Token response (live):** `access_token` (a JWT), `token_type: Bearer`, `expires_in: 300`,
  `refresh_expires_in: 0`, `not-before-policy`, `scope: "profile email"`. It looks like Keycloak.
  **No `refresh_token` is returned.** The Postman collection stores one if it is present, but the
  integration environment doesn't send it.
- **Refresh:** ask for a new client-credentials token before the old one expires. Pyxis caches the
  token and renews it 60 s early, so about every 4 minutes. If Jinius ever returns a
  `refresh_token`, the client tries the `refresh_token` grant first and falls back to client
  credentials. That grant isn't documented, so the fallback is what matters. On a 401 the client
  gets a new token and retries once.
- **Headers on every call:** `Authorization: Bearer <access_token>`, `Accept: application/json`.
  Bodies are `application/json`, or `multipart/form-data` for file uploads.
- **Legal-entity context:** the token carries it. The JWT has a `legalEntity` claim (a GUID,
  **live**), and the API takes the calling entity from the token ("extracted from the headers").
  There's **no legal-entity id header or parameter**, so `.env` needs no entity id. One
  client id = one legal entity.

## 3. Pagination and sorting

- List endpoints take `page` (from 1) and `pageSize`. Without them you get page 1 with 50 items.
  Each answer includes `pageResponse: {currentPage, totalPages, totalItems}`. Keep the same
  `pageSize` from one request to the next, or pages overlap.
- `orderBy` (a field name) and `sortOrder` (`Asc` or `Desc`) control sorting. An unknown field is a
  400 (`"Ordering cannot be performed on the provided field bogus"`, **live**).
- Invoices can be sorted by documentNumber, orderReference, issueDate, dueDate, status,
  totalAmount, initial, net, vatAmount, discount and modificationDate. Credit notes can be sorted by
  documentNumber, issueDate, total, status and modificationDate. Remittances can be sorted by
  batchNo, paymentReferenceId, company, submittedOn, dueDate, invoiceCount, amount, status, paidOn
  and modifiedOn.
- Pyxis reads every page with `pageSize=100`, capped at 50 pages, and caches each list for
  `JINIUS_CACHE_S` (120 s).
- **Live:** `GET /v3/marketplace/shops` returns `pageResponse: null`.

## 4. Errors, rate limits, idempotency

- An error body looks like `{"StatusCode": "InvalidArgument", "Detail": "..."}`. These are gRPC
  status names (InvalidArgument, NotFound, ...). Several messages in `Detail` are joined with
  `" - "`. Some 400, 401 and 404 answers are documented as `text/plain` with an empty body.
- HTTP statuses: 200, 201 (created), 202 (remittance accepted), 400 (validation), 401 (token),
  404 (not found), 409 (an invoice number that already exists).
- **Live quirks:**
  - `GET /v3/invoices/{id}` answers 404 for an unknown GUID, 400 `"Empty Guid cannot be allowed"`
    for the all-zero GUID, and 403 with an empty body for an id that isn't a GUID.
  - The remittance list endpoints (`sent/payments`, `received/payments`, `processingIds`) answer
    **404 with the normal body and an empty list** when nothing matches.
  - `legalEntities/exists` needs **two of the three** tax fields. With one it answers 400, and with
    no match it answers 404.
  - `GET /v3/remittances/{unknown}` answers 404 with an empty body.
- **Rate limits:** not documented, and no rate-limit headers were seen live. Pyxis caches list
  responses and never polls in a loop.
- **Idempotency:** there are no idempotency-key headers. The natural keys are:
  - **Invoices:** the document number plus the issue year is unique, and a duplicate is a 409.
  - **Remittance files:** `remittanceAdviceId` (the batch number) is unique. A batch number can be
    resubmitted **only** if all its payments failed. Before it submits, Pyxis checks
    `GET /v3/remittances/processingIds?batchNo=` and returns the earlier submission instead.
  - **Payment references:** `paymentReference` must be unique across every batch.
  - **Manual payments:** before calling `markAsPaid`, Pyxis checks the invoice's payments for one
    with our reference.
- **Pyxis mapping:** any failure that stops a call becomes `JiniusUnavailable`. That covers a
  network error, a timeout (`JINIUS_TIMEOUT_S`, 20 s), a 401 after the retry, 5xx and unexpected
  4xx, and the subclass `JiniusApiError` keeps the status, code and detail. Pyxis answers it with
  **503**, from the routers and from a global handler in `main.py`, the same as the existing
  "not available" behaviour. A missing single document raises `KeyError`, as in the mock.

## 5. Endpoint groups Pyxis uses

Money comes as decimal euros (doubles) and dates as ISO date-times. Pyxis converts them to integer
cents (half-up) and to `date`s in `parsing.py`.

### 5.1 Invoices (e-invoicing, also to the public sector)

| Call | Use |
| --- | --- |
| `GET /v3/invoices/receivable` | Invoices **we issued** (to collect). Filters: `status`, `issueDate` (one day), `modifiedAfterDate` / `modifiedBeforeDate`, `vatNumber` / `taxIdNumber` / `companyRegistrationNumber` (the other party), `ownBusinessUnitId` / `businessUnitId` (`notspecified` = none), `documentNumber`. Answer: `{documents: [Document], pageResponse}` |
| `GET /v3/invoices/payable` | Invoices **issued to us** (to pay). Same filters and shape |
| `GET /v3/invoices/{id}` | One Document |
| `POST /v3/invoices` | Issue an invoice (201 Document). See J1 below |
| `POST /v3/invoices/{id}/approve` · `/reject` (`{rejectionReason}`) | Recipient accepts or rejects |
| `POST /v3/invoices/{id}/void` | Issuer voids |
| `POST /v3/invoices/{id}/markAsPaid` | **Recipient** records a manual payment: `{paymentAmount, paymentMethod: Other / ManualCash / ManualCheque, invoicePaymentDate?, referenceNumber?, comments?, chequeDate?, bankCode?}`. The issuer then accepts or declines it |
| `POST /v3/invoices/{id}/acceptPayment` · `/declinePayment` · `/payments/{pid}/accept` · `/decline` | Issuer settles manual payments |
| `POST /v3/invoices/{id}/setAsPaid` | Issuer records a payment |
| `POST /v3/invoices/{id}/payments` | Recipient pays through OneBank (`{paymentAmount}`), which needs the 1bank payment settings. Answer `{invoiceId, paymentStatus}` |
| `.../attachPdf`, `.../supportingFiles`, `GET .../files/{fileId}` | Files. Downloads return `{files: [{url, id, filename, mimeType}]}` with expiring URLs |
| `POST/GET /v3/invoices/{id}/creditNotes` | Credit notes attached to an invoice |

A **Document** (an invoice or credit note) has the fields `id` (GUID), `kind`, `documentNumber`,
`currency` (default EUR), `status`, `issueDate`, `dueDate`, `modificationDate`, `description`,
`orderReference`, `contractNumber`, the issuer and recipient tax fields (`issuerVatNumber`,
`issuerTaxIdNumber`, `issuerCompanyRegistrationNumber`, and the same with `recipient...`), the
business unit ids or identifiers, `issuerLegalEntityDetails` and `recipientLegalEntityDetails`
(`registeredBusinessName`, address, country), `deliveryDetails`, `vatExemptionReasons`,
`lineItems[]` (`code`, `description`, `quantity`, `unit`, `price`, `discountPercentage`,
`taxPercentage`, `discount`, `lineTotal`, `taxAmount`), and the totals `net`, `vatAmount`,
`totalAmount`, `discount` and `initial`. It also has `documents[]` (linked credit notes) and
`payments[]` (`kind`: OneBankB2B, OneBankDirectLink, Manual or JccDirectLink, plus `id`,
`transactionId`, `amount`, `status`, `invoicePaymentDate`, `referenceNumber`, ...), and finally
`revisionNumber` and `lastActionComment`.

Invoice statuses are WaitingApproval, Approved, Paid, Rejected, Voided and InReview. The guide
draws the transitions as a diagram only. Pyxis maps them like this:

| Jinius | Pyxis `InvoiceStatus` | amount_cents |
| --- | --- | --- |
| Paid | `paid` (paid_date = the latest payment date, else modificationDate) | totalAmount |
| Voided, Rejected | `cancelled` | totalAmount |
| WaitingApproval, Approved, InReview | `open`, or `overdue` once dueDate has passed | totalAmount minus settled payments (partial payments are allowed) |

Payment visibility differs by side. The recipient sees OneBank payments that are pending approval,
but the issuer only sees completed ones. Rejected payments aren't shown to either side.

Enumerations accept either the string or the number. VAT (`taxPercentage`) can be None,
Exempted, FivePercent, NinePercent, NineteenPercent, ThreePercent, ReverseCharge, ExportItem,
EeaIntraCommunity or OutsideVatScope. Units can be Boxes, Kilos, Pieces, Litres, Activity,
Months, Days, Hours, SquareMeters, CubicMeters, Meters, Kilometers or KilowattHours. Jinius
re-checks the line and document totals, allowing 1 cent of rounding per line.

**Creating an invoice:** the recipient must be **registered on Jinius**, and at least two of its
three tax fields must match its record. Line items are required. Without a recipient on Jinius
there is a 404 ("No Legal Entity found ..."). A duplicate number is a 409.

### 5.2 Credit notes

There are standalone ones (`POST /v3/creditNotes`, `/approve`, `/void`) and ones attached to an
invoice. They're listed with `GET /v3/creditNotes/issued` and `/received`. Statuses are Created,
Approved, Voided, Reserved and Settled. **Pyxis doesn't use these yet.**

### 5.3 Legal entities (contacts and companies)

| Call | Use |
| --- | --- |
| `GET /v3/legalEntities/exists?VatNumber=&TaxIdentificationNumber=&CompanyRegistrationNumber=` | `true` or 404. Needs ≥ 2 fields (**live**) |
| `GET /v3/legalEntities?...` (same params) | "Under development". Returns `{legalEntities: [{name, taxIdNumber, vatNumber, companyRegistrationNumber, businessUnits: [{id, name, address, city, postcode, countryCode, identifiers}]}], pageResponse}`. Needs ≥ 2 fields, and there's no listing of all entities |

There's **no contacts or address-book endpoint** and no search by name.

### 5.4 Payments

- `POST /v3/payments/setAsPaid` lets the **issuer** settle several invoices (and standalone credit
  notes) of the same buyer at once. The body is `{invoiceAmounts: [{id, amount}],
  creditNoteAmounts?, totalPaymentAmount, invoicePaymentDate?, referenceNumber?, comments?,
  paymentMethod?, ...}`, and the total must equal the invoices minus the credit notes.
- `GET /v3/payments/{id}` returns a payment report: `{id, invoiceIds, creditNoteIds,
  paymentAmount, currency, kind, status, oneBankEndToEndId, invoicePaymentDate, referenceNumber,
  chargesDetails, ...}`. The id comes from an invoice's `payments[]`.

### 5.5 Remittance management

Remittance management is a **payment channel with advice built in**. The buyer submits one
"remittance advice" file for a batch of supplier payments. Jinius validates it and **initiates the
payments in 1bank through the company's B2B APIs**, and a 1bank signatory approves or rejects them
there. Jinius then follows the bank status and **emails each supplier a link to a report** listing
the invoices that payment covers. It needs the entity's *Payment Settings* (1bank B2B) to be set
up. **Live:** without them even the validation call answers 400 with
`"OneBank payments deactivated. Please configure or re-authorize your OneBank payment settings"`.

| Call | Use |
| --- | --- |
| `POST /v3/remittances/filevalidation` (multipart: `file`, `remittanceExecutionMethod` = Unspecified / Group / Mass) | **Checks only, no payment.** Returns `{remittanceValidationStatus: ValidationSuccessful / ValidationFailed, validationErrors: [{errorCode, errorDescription, company, field}]}` |
| `POST /v3/remittances` (multipart: `file`, `RemittanceExecutionMethod`, `GroupCompanyCode` for a group payment) | Submit, which **pays**. Answers 202 `{processingStatusId}` |
| `GET /v3/remittances/{processingId}` | `{batchNo, submittedAt, totalAmount, totalAmounts[], remittanceStatus, validationErrors, failedDescription, errorCode, remittancePaymentsProgress: {allRemittancePaymentsStatus}}` |
| `GET /v3/remittances/processingIds?batchNo=&submissionDateFrom=&submissionDateTo=&remittanceStatus=` | Recovers lost processing ids (`remittanceProcessStatuses[]`) |
| `GET /v3/remittances/sent/payments` (filters: submission dates, `batchNo`, `paymentStatus`, `currency`, modified dates) | `{payments: [RemittancePayment], pageResponse}` |
| `GET /v3/remittances/payments/{paymentReferenceId}` | One sent payment |
| `GET /v3/remittances/received/payments` | Remittances **paid to us** (we are the supplier) |
| `GET /v3/remittances/invoices?paymentId=` · `/received/payments/invoices` | The invoices behind a payment (`buyerInvoiceNumber`, `supplierInvoiceNumber`, `amount`, `paymentStatus`, `executionDate`, `documentId`, ...) |

- **Submission status** (`remittanceStatus`): Processing, ValidationSuccessful, Submitted, Failed
  or ValidationFailed.
- **Payments status** (`allRemittancePaymentsStatus`): Unspecified, Pending, Failed or Completed.
- **Per-payment status:** PendingApproval, Paid, Failed, RejectedByUser, DocumentValidationFailed
  or Expired.
- **Payment type:** General (no invoices, such as a prepayment) or Invoices.

A sent **RemittancePayment** carries `paymentId`, the supplier's tax fields,
`paymentReferenceId`, `amount`, `currency`, `status`, `toAccountIban`, `company`,
`fromAccountId`, `paidOn`, `batchNo`, `invoiceCount`, `submittedOn`, `bankTransactionNumber`,
`email`, `actualExecutionDate`, `paymentType` and `chargesDetails`. Bank charges can still change
until `chargesMonitor.status` is Closed.

**The advice file (JSON)** is what Pyxis builds, in `parsing.remittance_file`:

```json
{ "groupHeader": { "remittanceAdviceId": "<unique per file>", "creationDateTime": "2026-12-01T09:30:00",
                   "executionDate": "2026-12-05", "numberOfPayments": 1, "totalAmount": 525.00 },
  "payments": [ {
    "paymentDetails": { "debtorDetails": { "accountNumber": "<BoC account, digits only>" },
                        "creditorDetails": { "iban": "CY..", "creditorName": "Supplier Ltd" },
                        "amount": 525.00, "currency": "EUR", "paymentReference": "<unique>" },
    "supplier": { "companyName": "..", "taxIdentificationNumber": "..", "vatNumber": "..",
                  "companyRegistrationNumber": "..", "email": ".." },
    "invoices": [ { "buyerReferenceNumber": "<our bill id>", "supplierInvoiceNumber": "..",
                    "amount": 525.00, "currency": "EUR", "discount": 0, "issueDate": "2026-11-15" } ] } ] }
```

The rules for the file:

- Two of the three supplier tax fields are needed to match the supplier on Jinius.
- The debtor must be a **Bank of Cyprus** account number, digits only.
- The file has one execution date, today or later.
- A file can hold at most 2,000 payments and 20 MB.
- The file name follows `YYYYMMDD_BatchNo_XX`.
- An ISO 20022 pain.001.001.03 XML variant also exists. Pyxis doesn't use it.

### 5.6 Marketplace (shops and orders)

| Call | Use |
| --- | --- |
| `GET /v3/marketplace/shops` | The entity's shops: `{shops: [{shopName, shopId, address{street, city, zipCode, country}, shopBuDetails}], pageResponse}` |
| `GET /v3/marketplace/orders/shop/{shopId}` (filters: `orderState`, `shippingStatus`, `shippingType`, `businessUnitId`, `createdDateFrom` / `To`) | `{orders: [{orderId, shopId, orderLines[{orderLineId, shipmentDetails{tracking}, orderState}], orderState, shippingDetails{...}, createdDate, isGift}], pageResponse}` |
| `POST/GET .../order/{orderId}/waybill`, `.../notifyallcarrier`, `PUT .../cancelnotification` | ACS courier waybills (`{voucherNumber, fileBase64}`) and pick-ups (`{date, timeFrom, timeTo}` → `{pickUpId}`) |

Order states are Staging, WaitingAcceptance, WaitingDebit, WaitingDebitPayment, Shipping,
Shipped, ToCollect, Received, Closed, Refused, Canceled and Refunded. An **order has no prices,
totals or products**, and the API **can't create a shop, list products or show other merchants'
listings.**

### 5.7 Not in the API at all

- Tenders (RFTs, bids, awards).
- Supplier invitations or network onboarding.
- Creating a Marketplace shop, products and prices.
- Webhooks or event callbacks of any kind. Change detection is polling with `modifiedAfterDate`.
- Bank details (IBAN) on invoices.
- Contacts.
- A "who am I" endpoint for the entity's own tax fields.
- Rate limits.
- A production base URL.
- A refresh-token flow.
- Idempotency keys.

## 6. What each Pyxis feature maps to

Capability switches:

- `JINIUS_STORY`: `overlay` (the default) makes the live calls but keeps the demo story's numbers,
  like `BOC_STORY`. `off` shows the entity's own documents.
- `JINIUS_MOCK_FEATURES` (`invites,tenders,shop`) lists the features that keep using the mock
  gateway. Leave one out and it answers 503.
- `JINIUS_REMITTANCE_MODE`: `advice`, `pay` or `off`.

| Pyxis feature | Jinius endpoint(s) | Status |
| --- | --- | --- |
| Invoices & bills page, receivables (`/ledger`, forecast inputs) | `GET /v3/invoices/receivable` (all pages) → `Invoice` | **Real** (`JINIUS_STORY=off`). With overlay the call is live but the demo invoices are shown |
| Invoices & bills page, payables, Payments agent inputs | `GET /v3/invoices/payable` → unpaid `Bill` (`source="jinius"`, supplier VAT, TIN and registration no., invoice number) | **Real**. Jinius bills have **no IBAN**, so they're left out of the BoC batch (`supplier_iban` is empty) |
| Collections reminders (overdue invoices, JCC pay links) | Receivables + `status` / `dueDate`. The reminder itself stays Pyxis's own, with the JCC pay link | Real data, Pyxis channel. Jinius has no "send reminder" endpoint |
| J1 public-sector e-invoicing nudge | Receivable invoices already are Jinius e-invoices. On approval Pyxis reads `GET /v3/invoices/{id}` and reports `delivery: on_jinius` with its status. New invoices would need `POST /v3/invoices` (line items + recipient registered on Jinius) | **Real** for invoices read from Jinius. **Creating** e-invoices isn't wired (Pyxis invoices have no line items); demo invoices keep the existing "queued" result |
| Public / private customer flag | Heuristic on the recipient's registered name (municipality, ministry, school, δήμος ...) | Real data, our heuristic (Jinius has no sector field) |
| J2 supplier invites | No endpoint. `legalEntities/exists` (2 of VAT, TIN, reg. no.) tells whether a supplier is on Jinius; suppliers seen on payable invoices count as on Jinius | **Mock** for invitations. The network check is real when tax fields are known |
| J3 Jinius Tenders | No endpoint | **Mock** gateway (`JINIUS_MOCK_FEATURES=tenders`) |
| J4 Marketplace shop | `GET /v3/marketplace/shops` (reads the real shop). Creating one has no endpoint | Read **real**, create **mock** |
| Marketplace sales (activity panel, ledger sales, opportunity checks) | `GET /v3/marketplace/orders/shop/{id}` → `Sale` per order (refused, cancelled and refunded orders left out) | **Real count, amount 0**: orders carry no totals |
| Marketplace offers (procurement, can-I-afford-it search) | No catalogue endpoint | **Demo catalogue only.** `JiniusMarketplaceOffers` returns nothing |
| Opportunities feed (partner queue) | No endpoint (it's Pyxis's Partner API that Jinius would call) | **Mock** feed (`api/data/jinius_opportunities.json`) |
| J5 Jinius activity panel | Receivables + orders + shop (+ mock tenders and invites) | Mixed, as above |
| **Remittance for the BoC supplier batch** | See §7 | **Real** (`advice` mode by default) |
| Health and mode badge (`GET /integrations`) | none | `jinius`: demo, overlay, live or missing |

## 7. Remittance and the BoC batch

The Payments agent's "pay these supplier bills in one batch" proposal runs only after the owner
approves it. What happens on Jinius depends on `JINIUS_REMITTANCE_MODE`. Nothing happens on Jinius
in MOCK_MODE or without credentials, so the demo path is untouched.

- **`advice` (default):**
  - The BoC `POST /v1/massPayments` pays, as before. Then Pyxis builds the same batch as Jinius
    advice files, one per execution date, with `remittanceAdviceId` = the BoC batch id, and sends
    them to `POST /v3/remittances/filevalidation`. **No money moves.** The result (ValidationSuccessful,
    or the per-supplier errors) is stored in the proposal result, and so in the audit log.
  - Bills that came from Jinius are marked paid there with `POST /v3/invoices/{id}/markAsPaid`
    (`paymentMethod: Other`, `referenceNumber` = the BoC batch id). The supplier sees the payment
    on its invoice and accepts it.
  - A Jinius failure is recorded and never undoes the bank payment.
  - The supplier doesn't get Jinius's remittance e-mail in this mode, because Jinius only sends it
    for payments it initiated itself.
- **`pay`:** the BoC mass payment is **not** sent, so nothing is paid twice. Instead
  `POST /v3/remittances` is called per execution date, so Jinius initiates the 1bank payments and
  e-mails every supplier its remittance advice. Submission is idempotent per batch number (it
  checks `processingIds?batchNo=` first). Poll it with `GET /v3/remittances/{processingId}`.
  - With `JINIUS_STORY=overlay` the submission goes to the **mock**, because the demo's suppliers
    and IBANs are fictional.
  - The B5 "hold the batch" action cancels BoC payments, so it doesn't apply to a Jinius
    remittance.
- **`off`:** nothing happens on Jinius.

The debtor account is `JINIUS_DEBTOR_ACCOUNT`, or the batch's debtor account with its digits only.
Supplier tax fields come from Jinius bills. The demo bills have none, so live validation reports
them as unmatched, which is the honest result.

## 7a. Pyxis's own `/jinius` endpoints (the "Through Jinius" page)

`api/app/routers/jinius.py`, `api/app/jinius_hub/`. These are the app's endpoints, not Jinius's.
Supplier invitations, Tenders and the shop have no Jinius API endpoint, so they always run on the
mock gateway (`JINIUS_MOCK_FEATURES=invites,tenders,shop`; leave a feature out and it answers `503`).
Every write is the owner's tap on a proposal and is audited. None of it changes the forecast or
the cash plan, and none of it is part of `/agents/run`. All need the business connection (`409`).

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/jinius/suppliers` | J2: suppliers not on Jinius, each with the Procurement agent's proposed invitation, plus counts |
| POST | `/jinius/suppliers/{id}/invite` | Sends that invitation through Jinius (audited) |
| POST | `/jinius/suppliers/{id}/dismiss` | "Not now" on that invitation (audited) |
| GET | `/jinius/tenders` | J3: quote requests sent as Jinius tenders (opened from a cost cut, `POST /offers/savings/{id}/switch`, or from Inventory), their replies and Pyxis's recommended winner (the cheapest same-quality reply below today's price) |
| POST | `/jinius/tenders/{id}/simulate-replies` | Demo control: the suppliers reply now instead of in about a minute. `403` unless the numbers are the demo story |
| POST | `/jinius/tenders/{id}/award` | Award to Pyxis's recommendation, or body `{reply_id}`. Jinius is told; audited. Not an order or a payment |
| GET | `/jinius/shop` | J4: the Marketplace shop (real shops are read from `GET /v3/marketplace/shops` when live) and its orders |
| POST | `/jinius/shop` | Creates the shop draft with the bakery's products for Jinius to review (mock: the API can't create shops) |
| GET | `/jinius/activity` | J5: the activity panel: invoices sent and paid, public-sector invoices, supplier counts, shop orders |

## 8. Open questions for the Jinius team

1. What is the production base URL, and is there a sandbox for 1bank payment settings?
2. Is there an advice-only remittance mode (payment made elsewhere, the advice e-mailed by Jinius)?
3. Are there endpoints or webhooks for tenders, invitations, shop or products, and invoice events?
4. What are the rate limits?
5. Is there a refresh-token grant?
6. Is there a "current legal entity" endpoint for our own tax fields?
7. Could order totals be added to `GET /marketplace/orders`?
