# Roadmap

Where Tameio goes after the hackathon. Each phase is a GitHub milestone, and the work items are
GitHub issues labelled by area (`area:bank`, `area:agents`, `area:forecast`, `area:web`, `area:security`,
`area:infra`, `area:business`).

## Where we are (end of the hackathon)

- PSD2 client for the BoC sandbox: tokens, consent, accounts, balances, statements, single and mass payments.
- 90-day forecast with an explainable event list; Smart Nicosia signal.
- Four agents (collections, payments, compliance, financing) with approval and an audit log.
- EN/EL UI, pitch deck, tests including a browser run of the demo.
- Demo data for one business; single tenant; no login.

## Phase 0: Hackathon follow-through (December 2026)

Goal: everything the demo implies actually works against live sandboxes.

- Run the full sandbox flow with real credentials; record every call in `docs/api-notes.md`.
- Jinius live client as soon as the API contract is shared (invoices, bills, sales).
- JCC test-mode pay links in reminders.
- Publish the repository (CC BY-SA 4.0) and the demo URL.

## Phase 1: Pilot (Q1 2027)

Goal: 20 Nicosia businesses use Tameio weekly on their real BoC accounts.

- Accounts and login (owner + accountant roles); multi-tenant data model with row-level isolation.
- Production PSD2 access: eIDAS QWAC/QSeal certificates, TPP onboarding (`/tpp`).
- Email delivery for reminders (with the business's own domain), notification digest.
- Forecast accuracy tracking: compare forecasts with what happened; publish accuracy per business.
- Onboarding for non-bakery sectors (café, retail, services): seasonality priors and elasticities.
- Success metrics: weekly active owners, € collected through reminders, days of warning before a gap.

## Phase 2: Product (Q2 2027)

- Mobile app (push notifications for proposals: approve from the lock screen).
- Recurring-cost and supplier detection from all accounts; categorisation the owner can correct.
- Scenario planning: "What if I hire someone in March?" "What if the hotel never pays?"
- VAT return preparation from Jinius documents (RegTech), social insurance deadlines.
- Accountant view across several clients.

## Phase 3: Bank integration (Q3 2027)

- Real lending decisions through BoC's credit APIs; in-app loan journey with document upload.
- Payment approval through 1bank signing for B2B batches; payment status reconciliation.
- Overdraft and invoice-financing offers as alternatives to a term loan.
- Bank-side dashboard: anonymised portfolio cash-stress signals (opt-in), lead routing to relationship managers.

## Phase 4: Scale (Q4 2027 and beyond)

- Available to every BoC business client, bundled with business accounts.
- Smart-city signals beyond Nicosia (Limassol, Larnaca, Paphos) as open data appears.
- Greek-first SME finance assistant: plain-language answers about the business's own numbers.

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
