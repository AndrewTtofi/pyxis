# API landscape: every API and dataset the prize-givers offer

Research done on 2026-11-27 (day 1 of the hackathon). Every claim has a link. **✅ tested** means we called the
URL from a laptop today with no account and got real data back. **⚠️ unverified** means a page or search result
says so but we could not confirm it. Facts already in [`boc-api-reference.md`](boc-api-reference.md) are only
summarised here.

Contents: 1. Bank of Cyprus · 2. Jinius · 3. The hackathon · 4. Nicosia and smart-city data · 5. JCC ·
6. Gaps / questions for the organisers.

## 1. Bank of Cyprus developer portal

### 1.0 Headline findings

1. **The full Swagger 2.0 specs are public.** Every API page on developer.bankofcyprus.com and
   sandbox.bankofcyprus.com embeds the complete spec (paths, headers, request and response schemas) in a
   `<script>` JSON blob at `api.explorer.apis[0]`, no login needed. That fixes the gap in
   [`boc-api-reference.md`](boc-api-reference.md) ("request body is not on the public pages"). To pull one:
   download e.g. https://sandbox.bankofcyprus.com/product/b2b-sb-apis-alias/api/1863 and parse the `<script>`
   tag that contains `"swagger":"2.0"`.
2. **The sandbox has more than we use.** The sandbox catalogue ([product list](https://sandbox.bankofcyprus.com/product))
   has 5 products: B2B-APIs-Product (B2B payments + **Customer API** + **JWS sign/verify**), PSD2-AISP-PISP,
   PSD2-AISP, PSD2-PISP and **psd2-customer-information-product**. Inside the PSD2 Payments API (sandbox
   v1) there are operations we have not touched: **standing orders, utility bill payments, funds check,
   payment history per account, group/payroll payments and XML mass payments.**
3. **The sandbox runs v1 only, and B2B shares the PSD2 base URL.** Health checks answer `200 metric_Status 200`
   on `https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/psd2/v1/{accnts,payment,subscription,groupAndMassPayments,customers,customer-info}/healthCheck`.
   Every `/v2/...` health check returns **404** (✅ tested). This answers open questions 1 and 2 in `boc-api-reference.md`.
4. **Production has products the sandbox lacks:** Funds Confirmation (PIIS), Branches (v1, v2), an
   **OpenID Connect provider** ("Sign in with Bank of Cyprus"), and the TPP Onboarding API.
5. **Commercial model:** "All PSD2 APIs can be used for free while B2B APIs are chargeable" ([FAQ](https://developer.bankofcyprus.com/faqs)).
   B2B customers get a "50% discount on commission fees for transfers/payments up to €50,000 within Cyprus and EU (SEPA)"
   ([BoC B2B APIs page](https://bankofcyprus.com/en-gb/Personal/Digital_Channels/services/B2B_APIs)).

### 1.1 Product catalogue (production portal)

Source: https://developer.bankofcyprus.com/product (2 pages, 13 products). Each plan page shows "unlimited"
next to each API, but you have to log in to subscribe (e.g. [product/2321](https://developer.bankofcyprus.com/product/2321)).

| Product | APIs inside | In sandbox? | Spec page |
| --- | --- | --- | --- |
| B2B-APIs-Product | B2B-Payments-API V1.1, **B2B Customer API** 1.0, PSD2_Accounts_API 1.1, PSD2_Subscription_API 1.0, OAuth extensions | ✅ (+ `jws_sign_verify_api`) | [491](https://developer.bankofcyprus.com/product/b2b-apis-alias/api/491), [494](https://developer.bankofcyprus.com/product/b2b-apis-alias/api/494), [503](https://developer.bankofcyprus.com/product/b2b-apis-alias/api/503), [512](https://developer.bankofcyprus.com/product/b2b-apis-alias/api/512) |
| BOC_PSD2_Payments_Product | PSD2-Payments-API V1.1 | ✅ (as PSD2-PISP / AISP-PISP) | [515](https://developer.bankofcyprus.com/product/2321/api/515) |
| PSD2-AISP-PISP-Product / PSD2-AISP-Product / PSD2-PISP-Product | Accounts v2, Subscription v2, Payments v2 | v1 versions only | [506](https://developer.bankofcyprus.com/product/psd2-aisp-pisp-alias/api/506), [518](https://developer.bankofcyprus.com/product/psd2-aisp-pisp-alias/api/518), [521](https://developer.bankofcyprus.com/product/psd2-aisp-pisp-alias/api/521) |
| psd2-customer-information-product | PSD2-CustomerAccountInfo 1.0 + Subscription | ✅ | [485](https://developer.bankofcyprus.com/product/2027/api/485) |
| PSD2-Funds-Confirmation-Product | PSD2-Funds-Confirmation-API | ❌ (404) | [500](https://developer.bankofcyprus.com/product/1666/api/500) |
| PSD2_Branch_V1, PSD2-Branches-V2 | Branch / Branches API | ❌ (404) | [1118](https://developer.bankofcyprus.com/product/1580/api/1118), [497](https://developer.bankofcyprus.com/product/1625/api/497) |
| OIDC-Provider-APIs-Product | `/.well-known/openid-configuration`, `/keystore/jwks.json` | ❌ (404) | [407](https://developer.bankofcyprus.com/product/2090/api/407) |
| oauthProduct, PSD2-Oauth-V2-Product | `/token`, `/introspect`, `/oauth2` metadata | ✅ (token) | [1097](https://developer.bankofcyprus.com/product/1705/api/1097), [1061](https://developer.bankofcyprus.com/product/psd2-aisp-pisp-alias/api/1061) |
| TPP-Onboarding-Product | `POST/PUT/DELETE /tpp` (developer, contact, `signingCertificate`; body must be JWS signed with an eIDAS QSeal) | ❌ | [422](https://developer.bankofcyprus.com/product/tpp-onboarding-alias/api/422) |

**Not in the catalogue at all** (searched both portals): loans origination, cards, FX quotes, e-statements
(PDF), insurance, investments, webhooks or notifications. Loan **accounts** do appear in account
data (see 1.3).

### 1.2 Auth, consent and onboarding

| Topic | Fact | Source |
| --- | --- | --- |
| App token | `POST {base}/oauth2/token`, `client_credentials`, `scope=TPPOAuth2Security`. "The Access token has a short lifetime of a few minutes" (samples show `expires_in: 3600`) | [Portal PDF](https://developer.bankofcyprus.com/system/files/2024-09/BoC%20APIC%20Portals%20Documentation.pdf), [how to access](https://developer.bankofcyprus.com/docs/how-to-access-and-call-our-apis) |
| User consent | Authorization-code flow (`scope=UserOAuth2Security`) with `subscriptionid` or `paymentid`; the user logs in to 1bank with UserID + passcode | Portal PDF |
| Token introspection | `POST /oauth2/introspect` (client_id, client_secret, token, token_type_hint) | [spec 1097](https://developer.bankofcyprus.com/product/1705/api/1097) |
| Subscription (consent) scopes | `accounts{balance, checkFundsAvailability, details, transactionHistory}`, `payments{amount, currency, limit}`, **`customerInformation{address, identification, pepinformation, personalInformation, telephone, reviewInformation}`**, `selectedAccounts[]`. Response adds `duration{startDate,endDate}` and `status` | spec [512](https://developer.bankofcyprus.com/product/b2b-apis-alias/api/512) |
| Subscription lifetime | "Subscription ID is valid for 180 days" (portal); the sandbox gives 90 (our own finding, `boc_sandbox.py`) | Portal PDF |
| List consents for an account | `GET /v1/subscriptions/accounts/{accountId}` | spec 512 |
| Required headers | `Authorization`, `journeyId` and `timeStamp` on every call; `subscriptionId` on account/payment calls; B2B mass and group payments also require **`originUserId`**; PSD2 initiate requires `customerIP`, `customerSessionId`, `customerDevice`, `loginTimeStamp`. Optional: `lang`, `correlationId`, `tppId`, `x-fapi-*` | specs 491, 515 |
| Payment signing | PSD2 payments: JWS signed with the TPP's eIDAS **QSeal**; sandbox offers `POST /jwssignverifyapi/sign` and `/verify` (body = any JSON) | Portal PDF, [sandbox spec 1857](https://sandbox.bankofcyprus.com/product/b2b-sb-apis-alias/api/1857) |
| Production onboarding: TPP | eIDAS QWAC (transport) + QSeal, then call TPP Onboarding API | Portal PDF |
| Production onboarding: B2B customer | "register through your banker using this form" ([application PDF](https://developer.bankofcyprus.com/system/files/2024-09/Application_for_1bank_B2B_apis_.pdf)); no transport cert; a signing certificate if making payments; B2B payments are then approved by a signatory in 1bank "Pending for Authorization" | Portal PDF, [BoC B2B page](https://bankofcyprus.com/en-gb/Personal/Digital_Channels/services/B2B_APIs) |
| OpenID Connect (production) | issuer `https://apis.bankofcyprus.com/df-boc-org-prd/prod/oidc-provider`; scopes `openid profile phone email address`; `authorization_code` only; RS256; userinfo at `/prod/v1/userinfo` (✅ fetched the discovery document) | [openid-configuration](https://apis.bankofcyprus.com/df-boc-org-prd/prod/oidc-provider/.well-known/openid-configuration) |
| Rate limits | Plans "can have a common rate limit"; usage is visible on the app page; production plan pages show "unlimited"; specs list HTTP **429**. No number is published. Our finding: without the four user-session headers the sandbox stops after 4 account calls | [FAQ](https://developer.bankofcyprus.com/faqs), spec pages |
| Sandbox test user | A username and passcode for the consent screen are published in the Portal PDF ("How to test our APIs" section). Not repeated here (team rule) | Portal PDF |

### 1.3 Every operation, and what Pyxis does with it

Paths are relative to `…/df-boc-org-sb/sb/psd2` (sandbox) or `…/df-boc-org-prd/prod/psd2` (production).
"Used" means `api/app/integrations/bank/boc_sandbox.py` calls it today.

| API | Operation | What it does / notable fields | Pyxis |
| --- | --- | --- | --- |
| Subscription | `POST /v1/subscriptions`, `GET/PATCH/DELETE /v1/subscriptions/{id}` | Consent lifecycle (see 1.2) | Used |
| Subscription | `GET /v1/subscriptions/accounts/{accountId}` | Which consents cover an account | Not used |
| Accounts | `GET /v1/accounts`, `/{accountId}`, `/{accountId}/balance` | Account fields: `accountType`, `IBAN`, `currency`, **`interestRate`, `maturityDate`, `lastPaymentDate`, `nextPaymentDate`, `remainingInstallments`** (so loan and deposit accounts expose their schedule), `balances[{amount, balanceType}]` | Used (balance); loan fields not used |
| Accounts | `GET /v1/accounts/{accountId}/statement?startDate&endDate&maxCount` | Transactions: `id, dcInd, transactionAmount, description, postingDate, valueDate, transactionType`, plus in v2 **`terminalId`, `runningBalance`, `fromToOtherAmount`**. No maximum period is stated in the spec ⚠️ | Used |
| PSD2 Payments | `POST /v1/payments/initiate` → authorize → `POST /{id}/execute`; `GET /{id}`, `/{id}/status`; `DELETE /{id}` | Single payment. Body also takes `executionDate`, `valueDate` (future-dated payments), `endToEndId`, **`attachments[{fileName, fileData}]`**, and creditor `billNumber` / `utilityCompany` | Implemented, not in the demo |
| PSD2 Payments | `POST /v1/payments/standingOrder/initiate` | **Standing order**: `frequency` ∈ DAILY, WEEKLY, FORTNIGHTLY, MONTHLY, QUARTERLY, SEMI_ANNUALLY, ANNUALLY; `initialAmount`, `recurringAmount`, `finalAmount`, `startDate`, `lastPaymentDate` → `authCodeNeeded`, `refNumber` | **Not used.** Fits "set aside VAT every month" or rent |
| PSD2 Payments | `GET /v1/payments/utilityBillCompanies` (and B2B `GET /v1/utilityBillCompanies`) | List of billers: `companyName, companyCode, amountCheckDigit, accountCheckDigit`. Pay one by setting creditor `utilityCompany` + `billNumber` (+ check digits) | **Not used.** Fits "pay the EAC / CYTA / municipal bill" |
| PSD2 Payments | `POST /v1/payments/fundAvailability` | Body `{accountId, transaction{amount, currency}}`: can this account cover X? | **Not used.** Fits "can I afford it" |
| PSD2 Payments | `GET /v1/payments/{paymentId}/funds-confirmation` | Funds check for an initiated payment | Not used |
| PSD2 Payments | `GET /v1/payments/accounts/{accountId}?startDate&endDate&maxCount` | **History of payments** from an account (status, creditor, charges) | Not used |
| PSD2 Payments | `POST /v1/payments/groupPayments/initiate` | PAYROLL or GROUP_PAYMENT from an uploaded file (`uploadedFile{fileName, fileData}`, `companyCode`, `total`) | Not used |
| PSD2 Payments | `POST /v1/payments/massPaymentsXML`, `GET …/massPaymentsXML/{id}` | Mass payments as an uploaded XML file | Not used |
| B2B Payments | `POST /v1/massPayments`, `GET /v1/massPayments?filename&endToEndId&transactionDate` | Bulk transfers (BoC, SEPA, SWIFT); per-row `chargesPaidBy` (debtor/creditor/split), `statusNotificationOption{email}`, `adviceNotificationOption{email}` (BoC emails the remittance advice), `executionDate`. Status per row: CPLT/RJCT/PDNG/AUTH, 9-digit `refNumber` | **Used** (supplier run) |
| B2B Payments | `POST /v1/payments/groupPayments`, `GET …` | Payroll / group payment as JSON rows (`type` PAYROLL or GROUP_PAYMENT; one debit on the statement) | **Not used.** Fits payroll |
| B2B Payments | `DELETE /v1/b2bPayments/{paymentId}` | Cancel a pending B2B payment | Not used. Fits "undo" in the approval flow |
| B2B Customer | `GET /v1/customers?maxCount` | `customers[{clientBusinessId, customerName}]`: the companies a 1bank user can act for | **Not used.** Fits multi-company / accountant view |
| Customer info | `GET /v1/customer-information/{userId}` | KYC record: addresses, identifications (PASSPORT/NATIONAL_ID/ARC, expiry), personal info, **PEP** entries, telephones | **Not used.** Fits onboarding prefill, the Compliance agent, ID-expiry alerts |
| Funds confirmation (prod only) | `POST /v2/funds-confirmation/fundAvailability` | PIIS funds check | n/a in sandbox |
| Branches (prod only) | `GET /v1|v2/branches?latitude&longitude&maxCount&pageNumber` | `branchName`, address, `atmAvailabilityFlag`, `atmBNA` (cash deposit ATM), `coinMachineAvailabilityFlag`, `branchType`, `distance` km | n/a in sandbox (pairs well with the city map: nearest coin machine for a cash business) |
| OIDC (prod only) | discovery + JWKS | "Sign in with Bank of Cyprus" | n/a in sandbox |

### 1.4 BoC public digital products (no public API unless stated)

| Product | What it is | API? | Source |
| --- | --- | --- | --- |
| 1bank (internet/mobile banking) | Business and personal online banking; business users approve pending B2B payments in the app | Only via the APIs above | [business digital services](https://www.bankofcyprus.com/wholesale/w_digital-banking/Services/), [Mobile app](https://bankofcyprus.com/en-gb/Personal/Digital_Channels/digital-banking/BoC_MobileApp) |
| QuickPay | P2P payments by phone number; QR-code QuickPay since Dec 2024 | No | [QuickPay](https://www.bankofcyprus.com/en-gb/Personal/Digital_Channels/digital-banking/QuickPay/), [Cyprus Mail](https://cyprus-mail.com/2024/12/13/boc-app-enables-instant-qr-code-payments) |
| B2B APIs | ERP connectivity: balances, history, payroll, multiple payments, file uploads | Yes (section 1.3) | [BoC B2B page](https://bankofcyprus.com/en-gb/Personal/Digital_Channels/services/B2B_APIs) |
| Jinius | B2B platform (section 2) | Shared at the event (Integrations API v3) | Our summary: `docs/jinius-api-reference.md` |
| Internet Factoring, Factors eSettlement | Online factoring and settlement (invoice finance) | No | [services page](https://www.bankofcyprus.com/wholesale/w_digital-banking/Services/) |
| Pay-in Machines, IBU Gateway, CISCO Online (brokerage) | Listed on the business digital page | No | same |
| Beneficiary verification, instant transfers | Payment features in 1bank | No | same |
| Fraedom, "Business Hub" | **Not found** on BoC's sites | – | searched |
| Insurance (EuroLife, General Insurance of Cyprus), investments | Group companies; no developer API linked from either portal | – | ⚠️ not researched in depth |

## 2. Jinius (BoC's B2B platform)

### 2.1 What Jinius does

| Module | What it does | Source |
| --- | --- | --- |
| Invoice management | Send and receive digital invoices and credit notes, approve them (two-step approval on Standard and up), pay them in Jinius, real-time status and history | [services](https://business.jinius.com.cy/services/), [BoC page](https://www.bankofcyprus.com/wholesale/w_digital-banking/Services/Jinius2/) |
| Payments | Link a corporate 1bank account; "Pay Others" via **1bank B2B APIs** (8-digit company UserID, "authorization lasts 365 days") or instant payments (1bank login per payment). Receiving: "We are currently accepting only Bank of Cyprus IBAN" | [support](https://business.jinius.com.cy/support/) |
| Remittance management | Bulk payments to multiple suppliers/invoices in several currencies; automatic remittance advice; outward SEPA at 50% off | [services](https://business.jinius.com.cy/services/) |
| Tenders | Buyers publish Requests for Tenders; suppliers find, bid and track. BoC itself moved its tenders and invoice processing to Jinius on 17 March 2025 | [support](https://business.jinius.com.cy/support/), [BoC announcement](https://www.bankofcyprus.com/en-gb/group/news-archive/Jiniusannouncement/) |
| Marketplace (to consumers) | Sell products; "Jinius handling marketing and shipping"; transaction fees apply | [services](https://business.jinius.com.cy/services/), [pricing](https://business.jinius.com.cy/pricing-plans/) |
| Cars Marketplace + Car Dealers' Portal | Vehicle listings with indicative BoC financing proposals; dealers submit finance applications and track them | [services](https://business.jinius.com.cy/services/) |
| Business network ("ecosystem") | Find suppliers and customers | same |
| **Public-sector e-invoicing** | Nicosia Municipality: B2B e-invoicing on Jinius from **1 May 2025** for municipal suppliers ("technically not mandatory"; €40 registration, €15/month, waived under €2,500/yr). Paphos Municipality joined Feb 2025. **Oct 2025: the government and all ministries** adopted Jinius e-invoicing; e-invoices "prioritised for payment within 20 days" | [Cyprus Mail Mar 2025](https://cyprus-mail.com/2025/03/28/nicosia-to-introduce-electronic-invoicing-for-businesses-in-may), [Paphos](https://cyprus-mail.com/2025/02/21/bocs-jinius-welcomes-paphos-municipality-to-digital-transactions), [Cyprus Mail Oct 2025](https://cyprus-mail.com/2025/10/24/public-sector-adopts-electronic-invoicing-through-jinius-platform) |

Onboarding: company registration, VAT/TIN, active bank account, ID, board resolution; review "usually within
2 business days"; a €1 transfer validates the account; sole traders get the Basic plan only
([support](https://business.jinius.com.cy/support/)).

### 2.2 Pricing (per month + VAT, 1-month free trial)

From [pricing-plans](https://business.jinius.com.cy/pricing-plans/):

| Plan | €/month | Invoices/month | Fee per Cyprus Gov invoice | Tenders | **API** |
| --- | --- | --- | --- | --- | --- |
| Basic | 15 | 75 | €1.25 | view/respond | No |
| E-commerce | 25 | 50 | €1.25 | 5 RFTs/yr | No |
| Standard | 35 | 300 | €1.00 | view/respond | page is inconsistent |
| Premium | 50 | 500 | €0.75 | create | "automated; API" (remittances) |
| Enterprise | 75 | 800 | €0.50 | create | **Yes** |
| Enterprise Max | 150 | unlimited | €0.15 | create | **Yes** |

So **an API exists commercially** ("automated invoice management via API", "remittances … API") on the upper plans.

### 2.3 Jinius API / developer documentation

| Question | Finding |
| --- | --- |
| Public API docs? | **None found.** No developer portal, and web searches for Jinius API documentation return nothing; the help centre https://help.jinius.com.cy/hc/en-us returns **403** to automated fetches. Our machine also failed DNS for `*.jinius.com.cy` (fetched via a web tool instead) |
| Integration partners (ERP) | Remittance: SAP B1 (Supernova, Centrix, Visionsoft), SAP S/4HANA (AMS), Oracle (Talent Team/NCR), Microsoft Dynamics 365 (Xenatus Global), Soft1 (EntersoftOne) and others. Invoicing: Datatech (mSales), Coprime. "To request an integration, email help@jinius.com.cy" ([support](https://business.jinius.com.cy/support/)) |
| Standards | Not stated (no Peppol, UBL or EN 16931 mention). Cyprus central government must accept EN 16931 e-invoices; Peppol BIS Billing 3.0 is most common; **no B2G or B2B mandate for suppliers** as of Oct 2026 ([EC eInvoicing in Cyprus](https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108880/eInvoicing+in+Cyprus)). Whether Jinius is a Peppol access point is ⚠️ unverified |
| Relationship to BoC APIs | Jinius *consumes* the 1bank B2B APIs for payments ([support](https://business.jinius.com.cy/support/)) |
| Hackathon "Jinius APIs" | The site names the prize but **publishes no API or requirement**. Our stub stays until the organisers share the contract |
| **Update 2026-11-28** | The organisers shared the Jinius Integrations API (v3: OAuth client credentials, invoices, credit notes, legal entities, marketplace shops/orders, payments, remittances). Our own summary and the Pyxis mapping: [`jinius-api-reference.md`](jinius-api-reference.md); setup: [`jinius-setup.md`](jinius-setup.md). The real client is `api/app/integrations/jinius/api_client.py` |

### 2.4 What Jinius evidently cares about (from its own pages)

More businesses on the platform (pricing is plan-based; "unlimited invoices until Nov 2026" promos), invoices
paid through Jinius over 1bank, public-sector e-invoicing volume, marketplace sellers, tenders, and car finance
leads for BoC. A Pyxis story that **onboards a small business to Jinius, sends and receives its invoices there
and pays suppliers through Jinius remittances** fits every one of these.

## 3. The hackathon (BoC Fintech Hackathon 7.0)

Sources: https://bochackathon.net/en/ ,
[Terms v2.0](https://bochackathon.net/en/terms-and-conditions-of-participation/),
[thematic areas](https://bochackathon.net/en/thematic-areas/), [agenda](https://bochackathon.net/en/agenda/).

### 3.1 Prizes and who pays

| Prize | Amount | Giver |
| --- | --- | --- |
| 1st / 2nd / 3rd | €7,000 / €4,000 / €2,000 | Bank of Cyprus (organiser) |
| Best use of the Jinius APIs | +€2,000 | Jinius by Bank of Cyprus |
| Best idea for applications in a Smart Cities environment | +€1,000 | Nicosia Municipality |
| Makerspace access | – | C4E (University of Cyprus) |
| 50% BSc/MSc scholarship (CS / Data Science) | – | University of Nicosia |
| 50% undergraduate scholarship | – | EUC Future Skills Hub |
| 25–50% MBA/MSc scholarship | – | Frederick University |
| **Payment gateway fee waiver for 3 years** | – | JCC |
| Access to IBM watsonx and IBM Bob | – | IBM |
| 20 hours of security consulting | – | Kyndryl |

"More awards will be announced soon" (homepage). No requirements are published for the Jinius or Smart Cities prizes.

### 3.2 Evaluation

Terms §9 lists 11 criteria, no weights (already mapped in [`winning-plan.md`](winning-plan.md)). The committee
scores "using a dedicated online form"; no appeal (§3, §9). The committee: George Kousis (BoC, Exec. Director
Technology & Operations), Andreas Theodosiou (BoC IT Services), Constantinos Kattirdjis (Microsoft),
Vasos Vasiliou (University of Cyprus), Yiannos Assiotis (JCC, Technology Infrastructure), Niki Ioannou
(Cytabusiness), Angelos Constantinides (Jinius team lead), Kyriakos Leonidou (Kyndryl), Menicos Mavrommatis
and Panayiotis Petrides (IBM), George Karamanolis (Crowdpolicy) ([homepage](https://bochackathon.net/en/)).

**Mentors worth finding on site** (same page): Maria Prokopiou (Jinius team lead) for the Jinius API;
**Dimitris Angelidis (IT, Smart City Project of Nicosia Municipality)** and **Charalambos Papadopoulos (IT
Officer, Nicosia Municipality)** for city data; George Rallis (JCC Digital Channels) for JCC; several BoC
engineers (Stelios Kiayias, Nikolas Komodromos, Elias Spanos…) for the sandbox.

### 3.3 Rules that matter for delivery

| Rule | Source |
| --- | --- |
| Agenda: F2 "Final Proposal Submission" 14:00–15:00 Sunday; **stop coding 15:30**; pitches 16:30–19:30; winners 19:30–20:30 | [agenda](https://bochackathon.net/en/agenda/) |
| Friday: form F1 ("Needs" for mentor matchmaking) by 19:00, mandatory mentoring 19:30 | agenda |
| Solution declaration table: title, description, audience, **specifications covered, datasets required/used, APIs required/used, links, prerequisites for production, technologies/open source** | Terms §8 |
| Code, mockups and designs public under **CC BY-SA 4.0** | Terms §12 |
| "Sponsors, supporters and interested organisations may offer technology platforms or APIs" (none listed publicly) | Terms §11 |
| Teams of 1–6, present at the venue; legal entities and committee members/mentors excluded | Terms §3, §6 |

### 3.4 Themes that name what we build (verbatim sub-themes)

From [thematic areas](https://bochackathon.net/en/thematic-areas/):
- **Fintech for SMEs & Entrepreneurship:** "AI-powered cash flow management for small businesses",
  "Instant SME lending with alternative data", "Invoice financing & supply chain finance", "Fintech tools for the tourism sector".
- **Fintech for Smart Cities:** "Digital wallets for public transport and municipal services",
  "IoT payments for smart meters and devices", "**Automated parking pricing based on traffic data**",
  "Smart Contracts for energy and shared infrastructure".
- **Open Banking & Embedded Finance:** "Personal Finance Management with Open Banking APIs", "Super-app for Cypriot everyday life", "Embedded finance for e-commerce and tourism".
- **RegTech:** "Automated KYC/AML with AI and biometrics", "AI risk scoring for fair loan assessment".
- **Inclusive Fintech:** "Financial wellbeing tools for employees", "User-friendly banking apps for vulnerable groups".

### 3.5 What each partner evidently wants (inferred from what they publish and sponsor)

| Partner | Signals | What to show them |
| --- | --- | --- |
| Bank of Cyprus | API store with PSD2 free / B2B paid; B2B page targets "businesses … using an ERP system"; lending, factoring | Live sandbox calls, B2B payments (paid product), lending leads sized from real cash flow, more of their API surface (standing orders, bill payments, KYC) |
| Jinius | Plans priced per business; public-sector e-invoicing; marketplace; tenders | Businesses onboarded to Jinius, invoices exchanged and paid through it, government invoices "paid within 20 days" |
| Nicosia Municipality | Smart Nicosia: IOC control room, Smart Parking, Smart Waste, air sensors, pedestrian cameras, nextbike; e-invoicing via Jinius; JCC bill payment | Use their real open data (events RSS) + national transport data; a dashboard *for the Municipality*; ask for parking/footfall feeds |
| JCC | Gateway with pay-by-link, QR, Apple/Google Pay, recurring; prize = 3-year fee waiver (they want new merchants) | Real JCC test-gateway pay links in collection reminders |
| IBM / Microsoft / Kyndryl | watsonx + "IBM Bob" prize; security consulting prize | Sound AI design, security review (we have one) |
| Cytabusiness, Crowdpolicy, UCY | Telecoms/cloud, open-innovation platform, academia | Feasibility, open API for other teams |


## 4. Nicosia Municipality and smart-city data

### 4.0 What matters most for the Smart Cities prize (summary)

| Can we pull it live in the demo, for free, with no account? | Source | Why it matters for Pyxis |
| --- | --- | --- |
| ✅ **Yes**: Nicosia **events calendar** RSS (real events, dates and venues for the next ~2 weeks) | nicosia.org.cy | Swap our sample "city calendar" for the real one: "Egkomi Christmas Street Fest, 28–29 Nov, Leoforos 28is Oktovriou" |
| ✅ **Yes**: **Waze alerts** for all of Cyprus (jams, road closures with street names and coordinates), DATEX II | traffic4cyprus.org.cy (National Access Point) | "Road closed outside your shop" signal; 34 closures and 35 jams inside Nicosia at 17:57 today |
| ✅ **Yes**: **Roadworks** (DATEX II SituationPublication, 21 active works with start/end dates) | traffic4cyprus.org.cy | Roadworks that cut footfall, with start/end dates for the forecast (none inside Nicosia today) |
| ✅ **Yes**: **Bus GTFS** (NPT Nicosia, regenerated today 05:20) + **GTFS-Realtime** + stops CSV | motionbuscard.org.cy | Footfall proxy: buses per hour that stop near the shop |
| ✅ **Yes**: **nextbike** live stations (107 Nicosia stations, bikes per station) | api.nextbike.net | Live mobility proxy for the old town |
| ✅ **Yes**: **Air quality**, hourly JSON (Nicosia traffic + residential stations) | airquality.dli.mlsi.gov.cy | Context for terrace/outdoor businesses; "green" angle |
| ✅ **Yes**: **Weather**: 10-minute observations (XML) and a 5-day forecast for Lefkosia (TXT) | dom.org.cy | Rain cuts footfall; drives the bakery's weekend forecast |
| ✅ **Yes**: **CYSTAT** tourist arrivals and retail turnover index (PxWeb JSON API) | cystatdb.cystat.gov.cy | Seasonality priors for the forecast; macro context for the bank |
| ⚠️ Feed exists but **frozen since 5 Dec 2022**: live municipal parking availability | nicosia.org.cy RSS | Shows the gap: the Municipality's new Smart Parking (Yodiwo) has no public API. Ask for it |
| ❌ No public API: Smart Parking app, Smart Waste app, the IOC control room, pedestrian camera counts | smartnicosia.eu | Ask the Municipality on site (see §6) |

**The pitch line this supports:** "Pyxis already reads Nicosia's own events calendar, Waze road closures and bus
timetables. Give us the Smart Parking and pedestrian-counter feeds and every shop in the old town gets a
forecast that knows the city."

### 4.1 Portals

| Portal | URL | What it is | API |
| --- | --- | --- | --- |
| National open data portal | https://www.data.gov.cy/ | ~6,000 datasets, Drupal + DKAN (theme `ouc_ekan_theme`) | **The old CKAN API is gone**: `https://www.data.gov.cy/api/3/action/package_search?q=Nicosia` returns **404** (✅ tested, also `/api/3/action/package_list` and the DKAN metastore path). The developer page still points to DKAN 7.x docs ([page](https://www.data.gov.cy/el/ypostirixi-gia-programmatistes)). What works: per-dataset metadata as **DCAT-AP 2.0 JSON/XML** at `https://www.data.gov.cy/el/dataset/<node-id>/dcat-ap-2.0/json` (✅ tested on node 43). Search in HTML works with `?s=` (not `?keys=`): `https://www.data.gov.cy/el/search?s=GTFS` |
| Nicosia Municipality on data.gov.cy | https://www.data.gov.cy/el/search?f%5B0%5D=publisher%3A74 | **47 datasets**, all CC BY 4.0, all XML/RSS served from nicosia.org.cy, all "modified 16/01/2024" | Each resource is a direct RSS/XML URL on nicosia.org.cy (below) |
| National Access Point for traffic (NAP) | https://traffic4cyprus.org.cy/ | **Real CKAN** with 42 transport datasets (Public Works Dept, Waze, nextbike, Bolt, EV chargers) | ✅ `https://traffic4cyprus.org.cy/api/3/action/package_search?rows=200` returns JSON (count 42). Data endpoints on `fixcyprus.cy/gnosis/open/api/nap/datasets/...` and `traffic4cyprus.org.cy/swarco3/api/Data/...`, DATEX II XML |
| Smart Nicosia | https://smartnicosia.eu/ | The Municipality's smart-city programme (co-funded by "THALEIA 2021–2027"): IOC control room, environment, mobility, Wi-Fi, info points; apps: Smart Parking and Smart Waste (both by Yodiwo), nextbike, Novoville, BLE tags for disabled parking | **No API documented.** The "Open Data" section says data is "made available to the community" ([control room page](https://smartnicosia.eu/el/command-and-control-room)) but links only to the apps. Smart Parking live map is an embedded web app at `https://citizen-yodiwo.smartnicosia.eu` ([page](https://smartnicosia.eu/el/smart-parking)); air-quality values from 6 municipal sensors (AirQ#200–205) are rendered into the HTML of https://smartnicosia.eu/el/air-quality (scrapeable, no API) |
| Nicosia Municipality website | https://www.nicosia.org.cy/ | News, events, services, online applications | RSS feeds (below) |
| e-Lefkosia (bills) | https://www.nicosiamunicipality.org.cy/ | Municipal bill search and payment (`charges/invoice_search.asp`), links to JCCsmart biller `https://www.jccsmart.com/businesses/19336015` and to Novoville | None (web forms) |

### 4.2 Dataset-by-dataset

Format, frequency and licence come from each dataset's data.gov.cy page; "No account" means we downloaded it
anonymously today.

#### Nicosia Municipality (publisher 74, all CC BY 4.0)

| Dataset | Data URL | Format | Update (stated → observed) | No account | Sample fields | Live in demo? |
| --- | --- | --- | --- | --- | --- | --- |
| **Upcoming events (real feed)** | `https://www.nicosia.org.cy/el-GR/rss/events/` | RSS 2.0 XML, Greek only (`/en-GB/` returns 0 items) | live → 14 items, 26 Nov to 10 Dec 2026 | ✅ | `title`, `pubDate` (event start, +0300), `link`, `image/url`, `description` begins `28/11/2026- 29/11/2026 (10:30) \| Λεωφόρος 28ης Οκτωβρίου` (dates + venue, then HTML) | **Yes.** Best smart-city input we found. No CORS header, so fetch server-side |
| Upcoming events (the URL data.gov.cy lists) | `https://www.nicosia.org.cy/el-GR/rss/general/?path=/news/events/&num=200` ([dataset](https://www.data.gov.cy/el/dataset/eperhomenes-ekdiloseis-toy-dimoy-leykosias)) | RSS | "continuous" → **empty channel** | ✅ | none | No. Use `/rss/events/` above |
| Live parking availability (4 municipal car parks) | `https://www.nicosia.org.cy/el-GR/rss/parkingspaces/` ([dataset](https://www.data.gov.cy/el/dataset/trehoysa-diathesimotita-horon-stathmeysis-dimoy-leykosias)) | RSS | "continuous" → **frozen: `updatedon` Mon, 05 Dec 2022** | ✅ | `id`, `updatedon`, `title` (Tripolis, Ledras, Phaneromeni, D'Avila), `spaces` (-1 = no data), `geolocation` | No: stale. Good "ask" for the Municipality |
| Municipal car parks (static) | `https://www.nicosia.org.cy/rss/general/?path=/discover/parking/&num=200` ([dataset](https://www.data.gov.cy/el/dataset/dimotikoi-horoi-stathmeysis-toy-dimoy-leykosias)) | RSS | irregular | ✅ | name, capacity, image, X/Y | Static reference |
| Commercial streets | `https://www.nicosia.org.cy/rss/general/?path=/discover/shopping/&num=200` ([dataset](https://www.data.gov.cy/el/dataset/emporikoi-dromoi-toy-dimoy-leykosias)) | RSS | irregular | ✅ | name (e.g. "Λεωφόρος Αγίου Δομετίου"), description, link; `geolocation` empty | Static list of the city's official shopping streets |
| Announcements (incl. one-way changes, road closures) | `https://www.nicosia.org.cy/el-GR/rss/general/?path=/news/announcements/&num=50` and `https://www.nicosia.org.cy/el-GR/rss/socialmedianews/` ([dataset](https://www.data.gov.cy/el/dataset/anakoinoseis-2022-toy-dimoy-leykosias)) | RSS | continuous → latest item seen 28 Jan 2026 in socialmedianews; the announcements path returned 56 KB | ✅ | `title`, `description`, `pubDate`, `link` | Possible: keyword-match "μονοδρόμηση", "κλείσιμο δρόμου" |
| Public tenders 2012–2020 | e.g. [2020 dataset](https://www.data.gov.cy/el/dataset/dimosies-prosfores-2020-toy-dimoy-leykosias) | XML | irregular, stopped 2020 | ✅ | date, description, URL | No (old). Tenders now go through eProcurement |
| Points of interest (all), markets, restaurants, hotels, museums, theatres, squares, parks, cycle paths, transport, schools, sports, libraries, government buildings, worship, city map, artists | [publisher list](https://www.data.gov.cy/el/search?f%5B0%5D=publisher%3A74) e.g. [all POIs](https://www.data.gov.cy/el/dataset/ola-ta-simeia-endiaferontos-dimoy-leykosias), [restaurants](https://www.data.gov.cy/el/dataset/estiatoria-toy-dimoy-leykosias), [markets](https://www.data.gov.cy/el/dataset/dimotikes-agores-toy-dimoy-leykosias), [cycle paths](https://www.data.gov.cy/el/dataset/podilatodromoi-dimoy-leykosias) | XML/RSS | irregular (2017 releases) | ✅ (via resource pages) | name, description, X, Y | Map layers only |

Not on data.gov.cy (checked): roadworks/permits, business licences, waste collection schedule, municipal fees,
footfall, pedestrian counters, Smart Parking sensors.

#### Municipal services relevant to a small business (web forms, no API)

| Service | URL | Notes |
| --- | --- | --- |
| Online bill payment | https://www.nicosiamunicipality.org.cy/ ("ΠΛΗΡΩΜΗ", `charges/invoice_search.asp`) | Pays municipal charges; links to Nicosia Municipality's **JCCsmart** biller page `https://www.jccsmart.com/businesses/19336015` (Cloudflare blocked our fetch). The Municipality stopped taking cheques in 2024: card/cash, online via JCC ([Cyprus Mail](https://cyprus-mail.com/2024/07/31/nicosia-municipality-no-longer-takes-cheques)) |
| Municipal invoices by email, companies | https://www.nicosia.org.cy/el-GR/informations/applications/e-invoices/companies/ | Form: company name, registration no., address, email. Sign-up for e-invoices from the Municipality |
| Health certificate for premises (companies) | https://www.nicosia.org.cy/el-GR/informations/applications/health-certificate/companies/ | €50 fee, needs company certificate, premises type, trading name. A real compliance deadline Pyxis could track |
| Alcohol and tobacco licences, parking permits for companies/employees, property data | https://www.nicosia.org.cy/el-GR/informations/applications/ | Each is an online form |
| Waste / recycling / paper-bag collection schedule | https://www.nicosia.org.cy/el-GR/informations/garbage-recycling-paper-bag-collection-program/ | HTML text by parish and weekday (e.g. "Sunday & Wednesday evening: Arap Ahmet parish…"); no data file. Smart Waste app by Yodiwo ([iOS](https://apps.apple.com/cy/app/smart-waste-nicosia-city/id6468483190)) |
| Citizen requests | Novoville (https://webapp.novoville.com/), linked from e-Lefkosia and smartnicosia.eu | Third-party civic app; no public API found |

#### National datasets that cover Nicosia

| Dataset | Data URL | Format | Update | Licence | No account | Sample fields | Live in demo? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Bus timetables, NPT (Nicosia district)** | `https://www.motionbuscard.org.cy/opendata/downloadfile?file=GTFS%5C9_google_transit.zip&rel=True` ([dataset](https://www.data.gov.cy/el/dataset/dedomena-dimosion-metaforon-se-pragmatiko-hrono-real-time-passenger-information), [portal](https://www.motionbuscard.org.cy/opendata)) | GTFS zip (4.2 MB) | regenerated daily (files dated 27 Nov 2026 05:20; `feed_start_date` 20261127, `feed_end_date` 20270225) | CC BY 4.0 | ✅ | `routes.txt`: `100011,9,10,Makario - Pournara - Makario,,3,0000FF` | Yes (cache daily) |
| Bus GTFS, other operators | same pattern, files `2,4,5,6,10,11_google_transit.zip` (EMEL, OSYPA, OSEA, Intercity, LPT, PAME Express) | GTFS | daily | CC BY 4.0 | ✅ | as above | – |
| **Bus real time (GTFS-RT)** | `http://20.19.98.194:8328/Api/api/gtfs-realtime` ([NAP](https://traffic4cyprus.org.cy/dataset/publictransportrealtime_gtfs_rt)) | GTFS-RT protobuf (420 KB, `gtfs_realtime_version 2.0`) | live | CC BY 4.0 | ✅ | vehicle positions / trip updates | Yes (plain HTTP on a bare IP: proxy it server-side) |
| Bus real time (SIRI) | `http://20.19.98.194:8313/SiriWS.asmx?op=GetEstimatedTimetable` | SOAP | live | CC BY 4.0 | not tested | estimated timetable | – |
| Bus stops | `https://www.motionbuscard.org.cy/opendata/downloadfile?file=Topology%5Cstops%5Cstops.csv&rel=True` | CSV `;` | daily | CC BY 4.0 | ✅ | `code;description;description[el];description[en];lat;lon` → `1;Dionysios Solomos Square;…;35.17067;33.35894` | Yes |
| **Waze alerts** (crowd-sourced) | `https://fixcyprus.cy/gnosis/open/api/nap/datasets/waze_alerts/` ([NAP](https://traffic4cyprus.org.cy/dataset/waze_alerts)) | DATEX II v3 XML (426 KB) | live (`publicationTime` 2026-11-27T17:57) | CC BY 4.0 | ✅ | `type` (JAM, ROAD_CLOSED, HAZARD, ACCIDENT), `subtype` (e.g. HAZARD_ON_ROAD_POT_HOLE), `street`, `report_time`, lat/lon. 351 alerts island-wide; in a Nicosia box: 35 JAM, 34 ROAD_CLOSED, 7 HAZARD, 1 ACCIDENT | **Yes** |
| Waze traffic (jams, speeds) | `https://fixcyprus.cy/gnosis/open/api/nap/datasets/waze_traffic/` | DATEX II XML | live | CC BY 4.0 | ❌ returned **503** today | – | Retry |
| **Traffic events / roadworks** (Public Works Dept) | `https://www.traffic4cyprus.org.cy/swarco3/api/Data/SituationPublication` ([NAP](https://traffic4cyprus.org.cy/dataset/trafficevents)) | DATEX II v3 XML | live | CC BY 4.0 | ✅ | 21 `situationRecord`s, e.g. `MaintenanceWorks`, `overallStartTime` 2026-08-24, `overallEndTime` 2026-12-23, Greek `description`, lat/lon, `severity` | Yes (0 inside Nicosia today; mostly highways) |
| Traffic detectors (counts/speeds) | `https://www.traffic4cyprus.org.cy/swarco3/api/Data/MeasuredDataPublication` + `.../TrafficMeasurementSiteTablePublication` ([NAP](https://traffic4cyprus.org.cy/dataset/trafficsensors)) | DATEX II XML | live | CC BY 4.0 | ✅ responds, but today's payload had 92 site references and **no measured values** | – | Not reliable |
| Bluetooth journey times, VMS boards, CCTV, WIM | `swarco3/api/Data/BTMeasurementSiteTablePublication`, `VmsPublication`, `fixcyprus.cy/.../its_sensors/CCTV/` | DATEX II XML | live | CC BY 4.0 | not tested | – | – |
| Parking areas (static, 651 facilities, incl. Nicosia municipal) | `https://fixcyprus.cy/gnosis/open/api/nap/datasets/parking_areas/` | DATEX II Parking XML | static | CC BY 4.0 | ✅ | `parkingFacilityName` "Bastion Tripoli (Municipal)" / "Τρίπολις (Δήμου)", lat/lon. **No occupancy** | Map layer |
| Annual traffic census (Average Daily Traffic per road section) | [other roads](https://www.data.gov.cy/el/dataset/etisia-apografi-kykloforias-other-roads), [motorways](https://www.data.gov.cy/el/dataset/etisia-apografi-kykloforias-motorways) | CSV/XLSX | annual (latest file seen: 2014) | CC BY 4.0 | ✅ | road code, section, direction, ADT, PCU, trucks, buses | No (old) |
| **nextbike stations (live)** | `https://api.nextbike.net/maps/nextbike-live.json?city=206` | JSON | live | nextbike terms ⚠️ (the NAP copy is CC BY 4.0: [NAP](https://traffic4cyprus.org.cy/dataset/nextbike), `fixcyprus.cy/.../nextbikestations/` DATEX II) | ✅ | city 206 "Nicosia": 107 places, 196 bikes; place `{name: "Plateia Eleftherias / Lidras", lat, lng, bikes, free_racks}` | Yes |
| Bolt e-scooter stations, bicycle racks, cycleways, bus lanes, EV chargers, LEZ | [NAP list](https://traffic4cyprus.org.cy/api/3/action/package_search?rows=200) | DATEX II XML | varies | CC BY 4.0 | ✅ (listing) | – | Map layers |
| **Air quality, current** (Labour Inspection Dept) | `https://www.airquality.dli.mlsi.gov.cy/all_stations_data_PM` ([dataset](https://www.data.gov.cy/el/dataset/trehoyses-metriseis-atmosfairikon-rypon-api)) | JSON | hourly | **CC BY-SA 4.0** | ✅ | `station_1` "Nicosia - Traffic Station", lat/lon, `pollutants.date_time` "2026-11-27 17:00:00", PM₁₀ 12.9, PM₂.₅ 2.5, NO₂ 18.7, O₃ 71.2 | Yes |
| Air quality, historical | [dataset](https://www.data.gov.cy/el/dataset/istorikes-metriseis-atmosfairikon-rypon-api) | API | – | – | not tested | – | – |
| Smart Nicosia air sensors (6, AirQ#200–205) | https://smartnicosia.eu/el/air-quality | HTML only | live | not stated | ✅ (scrape) | temp, humidity, O₃, PM10, PM2.5 per sensor (Kyriakou Matsi PM10 70.6 today) | Scrape only |
| **Weather observations** (Met Dept, 38 stations) | `https://dom.org.cy/AWS/OpenData/CyDoM.xml` ([dataset](https://www.data.gov.cy/el/dataset/trehoyses-katagrafes-meteorologikon-stathmon-api)) | XML | 10 min | CC BY 4.0 | ✅ | `station_code`, `date_time` "2026-11-27 17:40 (Local Time)", `observation_name` "Air Temperature (1.2m)", value, unit | Yes |
| **Weather forecast, Lefkosia, 5 days** (WRF 2 km, with the Cyprus Institute) | `https://dom.org.cy/WRF4/00Z/02/Point_Values/Point_Values_LEFKOSIA.txt` ([dataset](https://www.data.gov.cy/el/dataset/trehoyses-problepseis-kairoy-point-values)); also Strovolos, Aglantzia, Egkomi, Lakatamia… | TXT columns | twice a day (00/12 UTC) | CC BY 4.0 | ✅ | `Time Temp RH WDIR WSPEED RR SLP` → `2026-11-27_12 20.3 40 40 7.0 0.0 1017.8` (RR = rain) | **Yes**: rain → weekend footfall |
| **Tourist arrivals, monthly** (CYSTAT) | PxWeb API `https://cystatdb.cystat.gov.cy/api/v1/el/8.CYSTAT-DB/Tourism/Tourists/Monthly/2021012G.px` ([dataset](https://www.data.gov.cy/el/dataset/afixeis-toyriston-miniaia)) | JSON / JSON-stat2 (POST a query) | monthly (latest 2026M10, updated 2026-11-17) | CC BY 4.0 | ✅ | variables `ΜΗΝΑΣ` (574 months), `ΜΕΤΡΟ` (count, YoY %) | Yes (cache) |
| Retail trade turnover index (value/volume, monthly) | [dataset](https://www.data.gov.cy/el/dataset/deiktis-axias-kykloy-ergasion-lianikoy-emporioy-ektos-mihanokiniton-ohimaton-etos-basis) → CYSTAT PxWeb table `0810033G` | PxWeb | monthly | CC BY 4.0 | metadata ✅ | index 2021=100 | Benchmark a shop's sales against the sector |
| Larnaca/Paphos airport daily traffic | [dataset](https://www.data.gov.cy/el/dataset/imerisia-aeroporiki-kinisi-air-traffic-aerodromioy-larnakas) | XLSX/CSV | annual files (to 2023) | CC BY 4.0 | – | daily arrivals/departures | No |
| Fuel price observatory | [dataset](https://www.data.gov.cy/el/dataset/paratiritirio-lianikon-timon-kaysimon-api) | XML API **on application** (by email; condition: offer a free consumer version) | live | CC BY-SA 4.0 | ❌ needs approval | – | No |
| Business register (companies, trade names) | [dataset 1026](https://www.data.gov.cy/en/dataset/1026) | CSV (Registrar of Companies) | ⚠️ not checked | ⚠️ | – | – | KYB / supplier checks |
| Awarded public contracts | [dataset 780](https://www.data.gov.cy/en/dataset/780) | ⚠️ not checked | – | – | – | – | Jinius Tenders context |

### 4.3 Gotchas for the build

- data.gov.cy has **no working CKAN API any more**. For Nicosia data go straight to the nicosia.org.cy RSS
  URLs; for transport use the traffic4cyprus CKAN API.
- The events feed is **Greek only**, and the venue sits inside `description` as `dd/mm/yyyy- dd/mm/yyyy (hh:mm) | <venue>`.
  We would need a small parser and a geocoder (the feed has no coordinates).
- `20.19.98.194` (GTFS-RT, SIRI) is **plain HTTP on a bare IP**. Fetch it server-side; browsers on our HTTPS
  site will block it as mixed content.
- None of the feeds send CORS headers. Proxy everything through `api/`.
- Licences: almost everything is **CC BY 4.0** (credit "Δήμος Λευκωσίας / data.gov.cy"). Air quality and fuel
  are **CC BY-SA 4.0**, which matches our own licence.

## 5. JCC Payment Systems

JCC is on the committee (Yiannos Assiotis) and gives a prize (3-year gateway fee waiver).

| Product | What it does | API / test environment | Source |
| --- | --- | --- | --- |
| **JCC Gateway** (e-commerce) | Hosted checkout, integrated checkout, direct API; 3-D Secure; tokenisation; subscriptions, instalments, two-phase (pre-auth) payments; refunds and reversals; DCC; Apple Pay and Google Pay; callbacks | **Public developer docs**: https://gateway.jcc.com.cy/developer/ . **Test base URL** `https://gateway-test.jcc.com.cy/payment/rest/` with form-encoded `.do` methods: `register.do` (create order → payment page URL), `registerPreAuth.do`, `getOrderStatusExtended.do`, `deposit.do`, `reverse.do`, `refund.do`, `instantPayment.do`, `motoPayment.do`, card binding (`bindCard.do`, `getBindings.do`…), `applepay/payment.do`, `google/payment.do`. Auth: API user `userName` + `password` (account with `-api` suffix) or a `token`; optional request signing with `X-Hash` / `X-Signature`. `dynamicCallbackUrl` per order for payment notifications | [REST API guide](https://gateway.jcc.com.cy/developer/en/integration/api/rest.html), [gateway product page](https://www.jcc.com.cy/jcc-online-solutions/jcc-gateway/) |
| Sandbox account | "A sandbox account is available in real time for free" (self-service sign-up; **we did not sign up**) | https://gateway.jcc.com.cy/developer/cabinet/index.html#/auth | [gateway page](https://www.jcc.com.cy/jcc-online-solutions/jcc-gateway/) |
| **Pay by Link** | Merchant Portal "Invoices": email/SMS a link to a payment page, one- or two-phase, due date | Portal feature (no API needed); `register.do` does the same by API | [pay-by-link doc](https://gateway.jcc.com.cy/developer/en/integration/structure/pay-by-link.html) |
| **Permanent payment links / Universal QR** | Reusable link (fixed or "arbitrary" amount), validity window, optional fields (address, email, name, phone) | Portal feature | [permanent links doc](https://gateway.jcc.com.cy/developer/en/integration/structure/permanent-payment-links.html) |
| CMS plugins | WordPress/WooCommerce, Magento, Joomla, Drupal, OpenCart, CS-Cart, PrestaShop, Shopify ("testing cannot be done on a local host") | Download from the docs | [plugins](https://gateway.jcc.com.cy/developer/integration/cms/plugins.html) |
| Test cards, go-live | Test card list; production = new API user password in the Personal Area, then activate | Docs | [test cards](https://gateway.jcc.com.cy/developer/en/integration/structure/test-cards.html), [moving to production](https://gateway.jcc.com.cy/developer/en/integration/structure/test-to-production.html) |
| **JCCsmart** | Bill-payment portal and app; businesses get real-time payment history, pay-by-link by email/SMS, batch invoices, paperless e-invoices. **Nicosia Municipality is a JCCsmart biller** (`jccsmart.com/businesses/19336015`, linked from e-Lefkosia) | No public biller API found; jccsmart.com blocks automated fetches (Cloudflare 403) | [JCCsmart](https://www.jcc.com.cy/jcc-online-solutions/jccsmart/) |
| JCCsmart Checkout, SoftPOS (Tap to Pay on Android), instalments, gift cards, loyalty (myLOYALTY, Antamivi), SEPA Direct Debits | Merchant products | ⚠️ no public API docs checked (Antamivi loyalty check exists in the gateway API: `loyalty/checkLoyalty.do`) | [jcc.com.cy](https://www.jcc.com.cy/) |
| **Trust services APIs** | Remote qualified e-signatures, eSeals, **Cypriot eID authentication**, Signing Portal workflows | "Free test environment", manual points to Ascertia SigningHub 8.4 API | [API solutions](https://www.jcc.com.cy/trust-services/api-solutions/) |

Relevance to Pyxis: our "Pay this invoice" link is a stub today. A real `register.do` call on
`gateway-test.jcc.com.cy` needs a free sandbox merchant account (owner's decision: it is a sign-up). JCC also
issues eIDAS certificates and e-signatures, which a production BoC TPP needs (QSeal).

## 6. Gaps / things to ask the organisers on site

**Jinius (for the +€2k prize)**
1. Where is the "Jinius API" for the hackathon: base URL, auth, sandbox tenant, Swagger? (Nothing is public; the paid plans list an API.)
2. Which operations: create/send invoice, list received bills, invoice status, mark paid, remittances, marketplace orders, tenders?
3. Invoice format (Jinius JSON, UBL / Peppol BIS 3.0?) and whether Jinius is a Peppol access point.
4. Do they want the payment leg through Jinius remittances (which call 1bank B2B APIs) or through BoC's APIs directly?
5. Judging focus for "best use": depth of integration, number of calls, business value, or onboarding new SMEs?

**Bank of Cyprus**
6. Confirm the sandbox is v1-only and that B2B shares the PSD2 base URL (our probes say yes). How do we approve a pending mass payment in the sandbox (no 1bank there)?
7. Can hackathon apps use `standingOrder/initiate`, `utilityBillCompanies` and `customer-information` in the sandbox, and which billers does the sandbox list?
8. Are Funds Confirmation, Branches and OIDC available on any test environment?
9. Is there a maximum statement period and a numeric rate limit for the sandbox plan?
10. Is there a sandbox for loan applications or any lending API, or should lending stay mocked?

**Nicosia Municipality (for the +€1k prize; ask Dimitris Angelidis / Charalambos Papadopoulos)**
11. Can we get read access to the Smart Parking (Yodiwo) occupancy feed? The open RSS parking feed has been frozen since Dec 2022.
12. Are the pedestrian/vehicle camera counts or the IOC platform available as an API or a sample export?
13. Is there a feed of roadworks, permits and street closures for the municipality (the national DATEX feed has none inside Nicosia today)?
14. Would the Municipality use a merchant-pressure dashboard by street (our `/city` second section), and what would they need from it?
15. Is an English version of the events RSS planned (`/en-GB/rss/events/` is empty)?

**JCC**
16. Can teams get a shared JCC test merchant for the weekend, or should each team self-register a sandbox?
17. Is there an API for JCCsmart billers (e.g. to show a business its municipal bills due)?

**Event logistics** (still open from `winning-plan.md`): pitch length and Q&A, where F2 is submitted, whether the demo must be live.
