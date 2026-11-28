# Pyxis — project instructions for Claude Code

Pyxis is an agentic AI CFO for Cypriot small businesses, built for BoC Fintech Hackathon 7.0
(27–29 Nov 2026, IDEA Innovation Center, Nicosia). The full product concept is in `CONCEPT.md`. Read it first.

## Hard constraints
- **Deadline:** coding stops Sunday 29 Nov 15:30, and pitches start 16:30. A working demo beats more features.
- **Licence:** code, mockups and designs produced during the hackathon must be published under CC BY-SA 4.0.
  Never copy proprietary code (Talanton, Hermeez, Palatium, client work) into this repo.
- **Demo path first:** the end-to-end Maria's-bakery flow in `CONCEPT.md` → "The 3-minute demo" must always work.
  Build features in the order that flow needs them.
- **Scope cuts, in this order:** Smart Nicosia signal first, then the Compliance agent.
  Never cut the live sandbox payment run or the forecast chart.

## Stack
- `web/`: Next.js (App Router, TypeScript), Tailwind + shadcn/ui, Recharts.
- `api/`: Python 3.12, FastAPI, Postgres (SQLAlchemy), forecasting with statsmodels or Prophet.
- Agents: deterministic planners over the forecast (an LLM is optional and only polishes wording when a key is
  configured). Every agent action is a *proposal* that needs explicit user approval, and every action is written
  to an `audit_log` table.
- Deploy: Azure Container Apps + Azure Postgres via GitHub Actions (`.github/workflows/deploy-azure.yml`, Terraform in
  `deploy/terraform/azure/`, off until `AZURE_DEPLOY_ENABLED=true`; see `docs/deploy-azure.md`, which also covers moving to the
  organisers' repo). Alternative: one small VM running `deploy/compose.prod.yml` (`docs/deploy.md`).
  Nothing that costs money is started without the owner's go-ahead.

## Integrations
| Integration | Status | Notes |
| --- | --- | --- |
| BoC PSD2 Accounts API | Real (sandbox) | https://developer.bankofcyprus.com/psd2-apis · sandbox: https://sandbox.bankofcyprus.com · flow: OAuth → POST Subscription → accounts/balances/statements |
| BoC B2B Payments API | Real (sandbox) | Bulk supplier run = `POST /v1/massPayments` after signing the batch with the sandbox signer (`jwssignverifyapi/sign`); app token + `subscriptionId` header, no user redirect. See `docs/boc-api-reference.md` |
| Jinius API | Real (integration env) | `https://api.integration.platform.cy`, OAuth client credentials (`JINIUS_CLIENT_ID/SECRET` in `.env`). Invoices receivable/payable, legal-entity checks, marketplace shops/orders, remittance (advice mode by default). Tenders, supplier invites, opportunities and marketplace catalogue have no API: mocked (`JINIUS_MOCK_FEATURES`). `JINIUS_STORY=overlay` keeps the demo story on real calls. See `docs/jinius-api-reference.md` |
| JCC pay link | Stub or test mode | "Pay this invoice" link in collection reminders |
| Loan decision | Mocked | Canned approval response |
| Nicosia footfall | Mocked | Small sample dataset in `api/data/` |
| Cyprus VAT calendar | Mocked | Hardcoded dates in `api/data/vat_calendar.json` |

Put all integrations behind an interface with a `MOCK_MODE` env flag, so the demo can fall back to fixtures if the
sandbox or Wi-Fi fails.

## Conventions
- Money is stored as integer cents in EUR.
- UI copy is available in English and Greek.
- Secrets live only in `.env` (never committed); provide `.env.example`.
- Keep a `docs/api-notes.md` with every real sandbox request/response that works, so others can reuse it.

## First tasks (status)
1. ✅ Scaffold `web/` and `api/` with a health check, CI, and deploy config.
2. ✅ BoC sandbox client: auth, subscription, accounts, balances, transactions (+ `MOCK_MODE`).
3. ✅ Seed data for "Maria's bakery" (`api/app/demo/scenario.py`, pinned by `DEMO_TODAY`).
4. ✅ 90-day cash-flow forecast endpoint + the timeline chart with the gap marked in red.
5. ✅ Agent loop (proposal → approve → execute → audit) and the Payments agent on the B2B API.
6. ✅ Collections agent, financing offer, Compliance agent, Smart Nicosia signal.

7. ✅ Full app: cash flow + what-ifs, invoices & bills, agents, can-I-afford-it, reports, financing, weekly brief,
   settings, alerts and cash safety buffer (one router + one component folder + one message file per page).

Next: run the real sandbox with credentials (record calls in `docs/api-notes.md`), Jinius live client
once the API contract is shared, see `docs/ROADMAP.md`.

## Guard rails
- `web/e2e/demo.spec.ts` is the 3-minute demo in a browser; it runs in CI and must stay green.
- `web/e2e/pages.spec.ts` audits every page (axe + overflow, EN/EL, before/after the plan). New pages go in its ROUTES.
- `api/tests/test_forecast.py` locks the demo story (a profitable bakery, ~8% margin; a timing-only February gap of
  about €4,600 that the actions shrink to under €1,000 and financing closes; cash grows over the year).
  If you change `scenario.py` or the engine, keep those tests passing.
