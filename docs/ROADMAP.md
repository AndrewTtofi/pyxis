# Roadmap

Where Pyxis goes after the hackathon. Each phase is a GitHub milestone, and the work items are
GitHub issues labelled by area (`area:bank`, `area:agents`, `area:forecast`, `area:web`, `area:security`,
`area:infra`, `area:business`).
The board is the [Pyxis roadmap project](https://github.com/users/AndrewTtofi/projects/10): what was built during the hackathon,
then one column per phase, with Start and Target dates for a timeline view.

## Where we are (end of the hackathon, 29 Nov 2026)

Built in three days and running from one `docker compose up -d`. What changed day by day is in
[CHANGELOG.md](CHANGELOG.md).

- **Bank of Cyprus sandbox, live:** 18 endpoints have run for real: OAuth, consent (subscription), accounts,
  balances, statements, signed mass payments and their status, payroll, utility bills, standing orders, funds check,
  cancelling a payment, loan facts (`docs/api-notes.md`). `MOCK_MODE=false BOC_STORY=overlay` keeps the demo story on
  real calls.
- **Jinius Integrations API, live:** a real client (OAuth client credentials, receivable and payable invoices,
  legal-entity checks, marketplace shops and orders, remittance advice) ran against the integration environment on
  28 Nov. Invitations, Tenders and shop creation have no endpoint and stay mocked.
- **Business side:** 90-day forecast and a 12-month growth path, what-ifs, "Can I afford it?", invoices and bills,
  all transactions with categories you can change, reports and PDFs, financing (bridge and growth loans with
  pre-approval and a lender pack), the funding advisor ("Cash or loan?"), guided plans, inventory and warranties,
  staff accounts, the weekly brief, alerts and a cash safety buffer.
- **AI helpers:** six of them (Collections, Payments, Compliance, Financing, Funding, Procurement). Every action is a
  proposal you approve, and every step goes to an append-only audit log the database enforces.
- **Assistant ("Ask Pyxis"):** chat and voice in English and Greek, answers from your own data with charts, prepares
  actions you still approve. A rules engine by default; any major language model with tool use (hosted or local) when turned on.
- **Personal side:** overview, spending, savings goals with a step-by-step path, big goals (home, car), investing,
  household bills, picks on Jinius Marketplace, spending tips.
- **Smart Nicosia:** real open data (municipality, Waze closures, the Met forecast, bus stops, nextbike) plus sample
  footfall in the forecast; city fees, parking pricing, a roadworks simulator and a city pulse PDF.
- **Partners:** a partner API (`/partner/v1`, keys, HMAC-signed webhooks) and portals for Bank of Cyprus and
  Jinius. JCC pay links run on a mock gateway that mirrors JCC's API (JCC test mode is optional).
- **Native iOS app** (SwiftUI) at feature parity with the web, in English and Greek, with voice.
- **Operations:** Prometheus, Alertmanager and Grafana (app and AI dashboards); Elasticsearch, Kibana and Filebeat
  for logs; GitHub Actions CI; Terraform for Azure Container Apps (written and tested, not applied).
- **Security:** three reviews with fixes and regression tests (`docs/security.md`).
- **Tests (28 Nov):** 794 API, 204 browser (Playwright with axe, EN and EL), 75 iOS (48 unit, 27 UI).
- **Not done yet:** user accounts and roles (single tenant, basic auth in front of the demo), production PSD2
  (eIDAS certificates), real loan decisions (a rules mock), measured forecast accuracy (synthetic history).

## Phase 0: Hackathon follow-through (December 2026)

Goal: everything the demo implies works on real data, not only the demo story.

- Fill the Jinius test legal entity with real documents and run `JINIUS_STORY=off` end to end.
- JCC test-mode pay links in reminders (`JCC_MODE=test`) with a real test merchant.
- Publish the repository (CC BY-SA 4.0) in the organisers' repo, and a hosted demo URL.

## Phase 1: Pilot (Q1 2027)

Goal: 20 Nicosia businesses use Pyxis weekly on their real BoC accounts.

- Accounts and login (owner + accountant roles); multi-tenant data model with row-level isolation.
- Production PSD2 access: eIDAS QWAC/QSeal certificates, TPP onboarding (`/tpp`).
- Email delivery for reminders (with the business's own domain), notification digest.
- Forecast accuracy tracking: compare forecasts with what happened; publish accuracy per business.
- Onboarding for non-bakery sectors (café, retail, services): seasonality priors and elasticities.
- Success metrics: weekly active owners, € collected through reminders, days of warning before a gap.

## Phase 2: Product (Q2 2027)

- Push notifications in the iOS app (approve a proposal from the lock screen). The app itself is built.
- Recurring-cost and supplier detection across all accounts (today: the operating account; categories can already
  be corrected).
- More scenarios: "What if the hotel never pays?" (one-off, invoice and bill what-ifs and "Cash or loan?" for a hire
  already exist).
- VAT return preparation from Jinius documents (RegTech), social insurance deadlines.
- Accountant view across several clients.

## Phase 3: Bank integration (Q3 2027)

- Real lending decisions through BoC's credit APIs, replacing the rules mock behind the partner API; document upload.
- Payment approval through 1bank signing for B2B batches (today they stay `PDNG` for a signatory); reconciliation.
- Overdraft and invoice-financing offers as alternatives to a term loan.
- Grow the BoC partner portal (built: applications, lender pack, decisions, webhooks) into portfolio cash-stress
  signals (opt-in) and lead routing to relationship managers.

## Phase 4: Scale (Q4 2027 and beyond)

- Available to every BoC business client, bundled with business accounts.
- Smart-city signals beyond Nicosia (Limassol, Larnaca, Paphos) as open data appears.
- An EU data-residency option for the assistant's LLM (the tools are plain functions, so the model is swappable).

## Business model

| Stream | Shape |
| --- | --- |
| SaaS fee | Monthly fee per business; free tier bundled for BoC business accounts |
| Lending | Revenue share / internal attribution for loans originated from the financing agent |
| Payments | Supplier runs and collections on BoC rails (B2B, JCC) |
| Jinius | Adoption driver: invoices and bills on Jinius make the forecast better |

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Forecast wrong → trust lost | Show accuracy, explain every event, keep humans approving |
| Regulatory scope of an "agent" moving money | Proposals only; payments signed by the owner through BoC's own flows |
| Data protection | Read-only consent, minimisation, EU hosting, audit log, DPIA before pilot |
| Bank API changes | Interfaces + recorded contract tests (`api/tests/test_boc_client.py`) |
| Low engagement | Weekly digest, lock-screen approvals, value shown in € collected |
