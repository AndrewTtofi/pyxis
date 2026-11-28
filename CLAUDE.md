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
- `web/`: Next.js (App Router, TypeScript), Tailwind + shadcn/ui, Recharts. Also serves the partner portals
  (`/partner/boc`, `/partner/jinius`) and the pitch deck (`/pitch`).
- `api/`: Python 3.12, FastAPI, Postgres (SQLAlchemy, Alembic), forecasting with statsmodels (Holt-Winters).
- `ios/`: native SwiftUI client of the same API (Swift 6, no third-party packages); see `docs/ios.md`.
- Agents ("Pyxis helpers" in the UI): deterministic planners over the forecast. Ask Pyxis uses a rules engine, or
  a language model when `ASSISTANT_ENGINE=llm` (any provider: Anthropic, OpenAI, Gemini, Mistral, Groq, OpenRouter,
  Azure OpenAI, local Ollama/LM Studio/vLLM/llama.cpp; `docs/assistant-api.md`; falls back to rules). Every agent action is a *proposal*
  that needs explicit user approval, and every action is written to the append-only `audit_log` table.
- Observability: `/metrics` + Prometheus/Alertmanager/Grafana (`deploy/monitoring/`), JSON logs + Filebeat/
  Elasticsearch/Kibana (`deploy/logging/`); `docker compose up -d` starts the app with both.
- Deploy: Azure Container Apps + Azure Postgres via GitHub Actions (`.github/workflows/deploy-azure.yml`, Terraform in
  `deploy/terraform/azure/`, off until `AZURE_DEPLOY_ENABLED=true`; see `docs/deploy-azure.md`, which also covers moving to the
  organisers' repo). Alternative: one small VM running `deploy/compose.prod.yml` (`docs/deploy.md`). Neither is deployed.
  Nothing that costs money is started without the owner's go-ahead.

## Integrations
| Integration | Status | Notes |
| --- | --- | --- |
| BoC PSD2 Accounts API | Real (sandbox) | https://developer.bankofcyprus.com/psd2-apis · sandbox: https://sandbox.bankofcyprus.com · flow: OAuth → POST Subscription → accounts/balances/statements. Test user 999999 / 112233, tick every account |
| BoC Payments + B2B Payments API | Real (sandbox) | Bulk supplier run = `POST /v1/massPayments` after signing the batch with the sandbox signer (`jwssignverifyapi/sign`); app token + `subscriptionId` header, no user redirect. Also single payments, `fundAvailability`, standing orders, `groupPayments` (payroll), utility billers, `DELETE /v1/b2bPayments/{id}`. See `docs/boc-api-reference.md` |
| Jinius API | Real (integration env) | `https://api.integration.platform.cy`, OAuth client credentials (`JINIUS_CLIENT_ID/SECRET` in `.env`). Invoices receivable/payable, legal-entity checks, marketplace shops/orders, remittance (advice mode by default). Tenders, supplier invites, opportunities and marketplace catalogue have no API: mocked (`JINIUS_MOCK_FEATURES`). `JINIUS_STORY=overlay` keeps the demo story on real calls. See `docs/jinius-api-reference.md` |
| JCC card payments | Mock gateway (default) or JCC test gateway (`JCC_MODE=test`) | "Pay this invoice" links in reminders, counter QR, refunds. See `docs/jcc-api.md` |
| Partner API + portals | Real (our own) | `/partner/v1/{boc,jinius}` with `X-Partner-Key`, signed webhooks; portals at `/partner/*`. See `docs/partner-api.md` |
| Loan decision | Mocked | Rules decision after `PARTNER_AUTO_DECISION_S`, or an officer decides in `/partner/boc` |
| Nicosia open data | Real snapshot + samples | data.gov.cy snapshot in `api/data/nicosia_open_data.json` (`CITY_LIVE=true` refreshes); footfall, cohorts and works are sample data |
| Language models | Optional | Ask Pyxis only, `ASSISTANT_ENGINE=llm` + `LLM_PROVIDER` (+ key for hosted ones); `LLM_TIMEOUT_S` 8 s, falls back to the rules engine |
| Email delivery | Not connected | Approved reminders are queued (`/agents/messages`), never emailed |
| Cyprus VAT calendar | Mocked | Hardcoded dates in `api/data/vat_calendar.json` |

Put all integrations behind an interface with a `MOCK_MODE` env flag, so the demo can fall back to fixtures if the
sandbox or Wi-Fi fails. `BOC_STORY=overlay` / `JINIUS_STORY=overlay` make real calls but keep the demo story's numbers.

## Conventions
- Money is stored as integer cents in EUR.
- UI copy is available in English and Greek, in the plain words of `docs/plain-words.md`.
- Secrets live only in `.env` (never committed); provide `.env.example`.
- Keep a `docs/api-notes.md` with every real sandbox request/response that works, so others can reuse it.
- New endpoints are documented in the matching `docs/*-api.md` and listed in `docs/api-reference.md`.
- Money-moving endpoints take a `locks.hold` lock on the item (no double payments, `docs/security.md` A2).

## First tasks (status)
1. ✅ Scaffold `web/` and `api/` with a health check, CI, and deploy config.
2. ✅ BoC sandbox client: auth, subscription, accounts, balances, transactions (+ `MOCK_MODE`).
3. ✅ Seed data for "Maria's bakery" (`api/app/demo/scenario.py`, pinned by `DEMO_TODAY`).
4. ✅ 90-day cash-flow forecast endpoint + the timeline chart with the gap marked in red.
5. ✅ Agent loop (proposal → approve → execute → audit) and the Payments agent on the B2B API.
6. ✅ Collections agent, financing offer, Compliance agent, Smart Nicosia signal.
7. ✅ Full app: cash flow + what-ifs, invoices & bills, agents, can-I-afford-it, reports, financing, weekly brief,
   settings, alerts and cash safety buffer (one router + one component folder + one message file per page).
8. ✅ Personal side, Ask Pyxis (rules + optional Claude, voice), growth plan, offers, statement upload, iOS app.
9. ✅ Live BoC sandbox (overlay story, rehearsed end to end), real Jinius client, JCC mock/test, real Nicosia data.
10. ✅ Smart loans, partner API + portals + webhooks, inventory, funding advisor, guided plans, staff, big goals,
    goal paths, all transactions, Money Pyxis found you.
11. ✅ Monitoring (Prometheus, Alertmanager, Grafana), JSON logs (Elastic), Azure Terraform, security audit
    (A1–A24), the 4-minute pitch (`/pitch`, `docs/pitch-deck.md`), the demo video script.

What was built, by day: `docs/CHANGELOG.md`. Next: see `docs/ROADMAP.md`.

## Guard rails
- `web/e2e/demo.spec.ts` is the 3-minute demo in a browser; it runs in CI and must stay green.
- `web/e2e/pages.spec.ts` audits every page (axe + overflow, EN/EL, before/after the plan). New pages go in its ROUTES.
- `api/tests/test_forecast.py` locks the demo story (a profitable bakery, ~8% margin; a timing-only February gap of
  about €4,600 that the actions shrink to under €1,000 and financing closes; cash grows over the year).
  If you change `scenario.py` or the engine, keep those tests passing.
- `web/e2e/live-sandbox.spec.ts` rehearses the stage path on the real BoC sandbox (opt-in: `E2E_LIVE=1`, needs credentials).
- Test counts on 28 Nov: API 794 (pytest), web e2e 204 (Playwright, desktop + mobile), iOS 48 unit + 27 UI.
- The pitch is final: don't change `web/app/pitch/deck.tsx`, `docs/pitch-deck.md` or `docs/pitch/` without the owner.
