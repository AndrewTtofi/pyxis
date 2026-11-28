# Pyxis

**Every SME has a bank. Almost none has a CFO.** Pyxis is an AI CFO for Cypriot small businesses. It reads the
business's Bank of Cyprus accounts and its Jinius invoices and bills, sees a cash shortfall about two months before
it happens, and prepares the fix: chase late customers, time supplier payments, set VAT aside and, only if a gap is
left, a Bank of Cyprus loan sized to it. Nothing moves without the owner's yes, and every step is in an audit log.
The SME keeps its cash, the bank lends at the right moment, and Jinius gains active merchants. Built for
**BoC Fintech Hackathon 7.0** (IDEA Innovation Center, Nicosia, 27–29 Nov 2026).

![Pyxis on the web and on an iPhone](web/public/pitch/web-and-iphone.png)

| | |
| --- | --- |
| ![Home: the February cash gap in red](docs/screenshots/dashboard-en.png) | ![Pyxis's plan, ready to approve](docs/screenshots/plan-en.png) |

The demo business is Maria's bakery in Nicosia: profitable (about 8% margin), but **€4,607 short on 12 February**
because the 13th salary, VAT and the quarterly flour order land before two late customers pay. One tap on Pyxis's
plan shrinks the gap to **€668**; a **€1,000** Bank of Cyprus bridge closes it. Then the growth plan (oven loan,
Jinius Marketplace shop, Jinius Tenders) adds **+€19,087 in year one**, with the oven paid back in 9 months.

## Contents

[Quick start](#quick-start) · [Features](#features) · [Real vs mocked](#what-is-real-and-what-is-mocked) ·
[Architecture](#architecture) · [iOS](#ios-app) · [Tests](#tests) · [CI/CD](#cicd) ·
[Monitoring and logs](#monitoring-and-logs) · [Security](#security) · [Deployment](#deployment) ·
[Pitch](#pitch) · [Docs index](#documentation-index) · [Licence](#licence-and-credits)

## Quick start

Needs Docker only. No keys: every integration runs on demo data by default.

```bash
git clone https://github.com/AndrewTtofi/pyxis.git && cd pyxis
cp .env.example .env            # MOCK_MODE=true: demo data, no secrets needed
docker compose up -d --build    # the app, monitoring and logs, all in one
```

| What | URL |
| --- | --- |
| The app | http://localhost:3000 (click **Try the demo**) |
| API and live OpenAPI docs | http://localhost:8000 · http://localhost:8000/docs |
| Pitch deck | http://localhost:3000/pitch (press **n** for speaker notes) |
| Partner portals | http://localhost:3000/partner/boc · http://localhost:3000/partner/jinius |
| Grafana (dashboards) | http://localhost:3001 |
| Prometheus | http://localhost:9090 |
| Alertmanager | http://localhost:9093 |
| Kibana (logs) | http://localhost:5601 |

Every port is bound to `127.0.0.1` and can be moved (`WEB_PORT`, `API_PORT`, `DB_PORT`, `GRAFANA_PORT`, ...).
The log stack (Elasticsearch, Kibana, Filebeat) needs about 2.7 GB of memory; leave it out with
`PYXIS_LOGGING=off` in `.env`. Just the app: `docker compose up -d --build db api web`.

**The demo.** The demo is pinned to 27 Nov 2026 (`DEMO_TODAY`), so it tells the same story every time. Start over
with `curl -X POST localhost:8000/demo/reset` (allowed only on the demo story: `MOCK_MODE=true`, or the sandbox
with `BOC_STORY=overlay`). The click-by-click run sheet
is [docs/demo-script.md](docs/demo-script.md).

**Switch to the live Bank of Cyprus sandbox.** Register an app on https://developer.bankofcyprus.com, then in
`.env` set `BOC_CLIENT_ID`, `BOC_CLIENT_SECRET`, `MOCK_MODE=false` and keep `BOC_STORY=overlay` (real consent,
account, balance and mass-payment calls, with the demo story's history, invoices and bills on top; `off` shows only
the sandbox's own data). Run `docker compose up -d --build api`. On the bank's login page use the public sandbox
test user **999999**, passcode **112233**, and **tick every account** on the consent page. To run the API on demo
data without editing `.env`: `MOCK_MODE_OVERRIDE=true docker compose up -d api`. Details:
[docs/api-notes.md](docs/api-notes.md), [docs/boc-api-reference.md](docs/boc-api-reference.md).

**Switch to the live Jinius integration environment.** Set `JINIUS_API_BASE_URL=https://api.integration.platform.cy`,
`JINIUS_CLIENT_ID` and `JINIUS_CLIENT_SECRET` (Jinius → Settings → Developer), with `MOCK_MODE=false`.
`JINIUS_STORY=overlay` keeps the demo story on real calls. See [docs/jinius-setup.md](docs/jinius-setup.md).

**Turn on a language model for "Ask Pyxis".** The default is a rules engine that answers the same questions
offline, for free, with no AI service: the demo never depends on a model. To let a model answer instead, set
`ASSISTANT_ENGINE=llm` and pick a provider. Hosted: `anthropic` (Claude, the default provider), `openai`, `gemini`,
`mistral`, `groq`, `openrouter`, `azure_openai`, each with its key. Local, with no key and no data leaving the
machine: `ollama`, `lmstudio`, `vllm`, `llamacpp`, or `custom` for any OpenAI-compatible URL.

```bash
ASSISTANT_ENGINE=llm
LLM_PROVIDER=ollama      # or anthropic, openai, gemini, ...
LLM_MODEL=llama3.1       # empty = the provider's default
LLM_API_KEY=             # hosted providers only (or ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, ...)
LLM_TIMEOUT_S=45         # default 8; local models usually need 30+
```

The model gets the same read-only tools, and its actions are still buttons you approve. On any error, refusal,
timeout or a model without tool support, the rules engine answers. Every provider, URL and default:
[docs/assistant-api.md](docs/assistant-api.md#language-models-assistant_enginellm). (`ASSISTANT_ENGINE=claude`
still works and means `llm` with `anthropic`.)

## Features

The UI is in English and Greek everywhere, on the web and on iOS. It uses plain words for non-technical owners
([docs/plain-words.md](docs/plain-words.md)).

### Business (for the owner)

| Page | What the owner does there |
| --- | --- |
| **Home** `/` | The briefing ("You'll be €4,607 short on 12 February"), the decisions waiting for a yes, next best moves, Money Pyxis found you, Nicosia this week |
| **Cash flow** `/cashflow` | The next 3 months week by week with the gap in red; every expected payment with its source; test a scenario ("new oven in January?"); the 12-month growth view |
| **All transactions** `/transactions` | Filter, sort, totals, change a category (rules remembered), CSV export |
| **Invoices & bills** `/invoices` | Who owes the business and whom it owes (Jinius), late-payment ageing, one-tap reminders with a JCC pay link, e-invoices, utilities, payroll |
| **Suppliers & offers** `/offers` | Same-quality cheaper suppliers; "Ask for prices" goes out through Jinius Tenders |
| **Loans & growth** `/financing`, `/loans`, `/funding`, `/plans` | The bridge offer and its schedule; smart loans with a pre-approval; "cash or loan?" and "can I hire?"; the growth package; guided step-by-step plans |
| **Inventory** `/inventory` | Equipment, stock and warranties; reorder on Jinius, ask for prices, claim a warranty |
| **Pyxis helpers** `/agents` | What each helper watches and may never do, the history of suggestions, the reminders it wrote |
| **Jinius** `/jinius` | Supplier invites, the Marketplace shop, tenders and activity |
| **Smart Nicosia** `/city` | Events and footfall in the forecast, parking pricing, municipal fees, roadworks simulator, the city pulse PDF |
| **Reports** `/reports` | Six months month by month, where the money goes, top customers and suppliers, PDF for the accountant or lender |
| **Weekly brief** `/brief` | The Monday note: decisions, this week's money, late payers, what's coming |
| **Can I afford it?** `/afford` | Yes / tight / not yet against the live forecast, and what would make it fit |
| **Staff** `/staff`, `/join/{code}` | Staff get Pyxis free: invite, join, open a Bank of Cyprus account |
| **Upload statement** `/import` | Use the business's own 1bank CSV or OFX instead of the demo data |
| **Settings** `/settings` | Consent and expiry, disconnect, profile, safety cushion, alerts, data export |

### Personal (the owner at home)

`/personal` (overview), `/personal/spending`, `/personal/transactions`, `/personal/save`, `/personal/goals` (and a
step-by-step path to every goal with Bank of Cyprus and Jinius), `/personal/offers` (better deals and Jinius picks
from your interests), `/personal/city` (Nicosia for residents), `/personal/invest`, `/personal/loans`.

### AI helpers and the assistant

- **Helpers (agents)** are deterministic planners over the forecast. They draft *proposals*; the owner approves.
  Collections (reminders with a pay link), Payments (move bills within terms, then one BoC bulk payment), Compliance
  (VAT reserve), Financing (bridge loan sized to the gap), Procurement (cheaper suppliers), Funding (cash or loan for
  big purchases and hiring), plus banking actions (payroll, utilities, e-invoices, hold a batch).
- **Ask Pyxis** (`/assistant/chat`): chat and voice in English and Greek. Its tools only read; any action it suggests
  is a button that goes through the same approval. Rules engine by default; optionally any major language model,
  hosted or local ([docs/assistant-api.md](docs/assistant-api.md)).

### Smart Nicosia

Real open data from Nicosia Municipality via data.gov.cy (commercial streets, car parks, markets, squares, events),
plus the Met forecast, traffic alerts, bus stops and nextbike stations. The footfall index, cohorts and planned works
are sample data, labelled as such. See [docs/smart-nicosia.md](docs/smart-nicosia.md).

### Partner portals and API

- **Bank of Cyprus portal** `/partner/boc`: loan applications the customer chose to share, with a lender pack PDF;
  the officer decides.
- **Jinius portal** `/partner/jinius`: marketplace opportunities and orders.
- **Partner API** `/partner/v1/{boc,jinius}/...`: the same queues for the partners' own systems, with an
  `X-Partner-Key` and optional signed webhooks (HMAC-SHA256, replay-safe). See
  [docs/partner-api.md](docs/partner-api.md).

## What is real and what is mocked

| Integration | Status | What Pyxis uses |
| --- | --- | --- |
| Bank of Cyprus PSD2 Accounts | **Real sandbox** (`MOCK_MODE=false`) | OAuth token, `POST/GET/PATCH/DELETE /v1/subscriptions` (consent), `/v1/accounts` (and loan accounts), balance, statement |
| Bank of Cyprus Payments | **Real sandbox** | Single payments (`/v1/payments/initiate`, execute, status), funds check (`fundAvailability`), standing orders, payroll (`groupPayments`), utility billers |
| Bank of Cyprus B2B Payments | **Real sandbox** | Supplier run: batch signed with the sandbox signer (`jwssignverifyapi/sign`), then `POST /v1/massPayments`, `GET /v1/massPayments?filename=`; hold a payment with `DELETE /v1/b2bPayments/{id}` |
| Jinius Integrations API v3 | **Real integration environment** | OAuth client credentials; receivable and payable invoices, mark as paid, marketplace shops and orders, legal-entity checks, remittance advice (`JINIUS_REMITTANCE_MODE=advice` by default) |
| Jinius invites, tenders, shop set-up, catalogue | Mocked | No API endpoint exists; a mock gateway answers (`JINIUS_MOCK_FEATURES`) |
| JCC card payments | Mocked (default) or JCC test gateway (`JCC_MODE=test`) | "Pay this invoice" links in reminders, counter QR, refunds |
| Nicosia Municipality | Real open data snapshot (CC BY 4.0) + sample footfall | `api/data/nicosia_open_data.json`; `CITY_LIVE=true` refreshes |
| Language models (Anthropic Claude, OpenAI, Gemini, Mistral, Groq, OpenRouter, Azure OpenAI; local Ollama, LM Studio, vLLM, llama.cpp) | Optional | Only "Ask Pyxis", only with `ASSISTANT_ENGINE=llm`; falls back to the rules engine |
| Loan decision, BoC products and rates, VAT calendar | Mocked | Canned approval, indicative products, hardcoded Cyprus VAT dates |
| Email and messaging | Not connected | Approved reminders are written and queued (the reminders list on `/agents`), but no email provider is wired in; sharing uses the device's WhatsApp / Viber / email links |

Every integration sits behind an interface. `MOCK_MODE=true` (the default) uses local fixtures, so the demo works
without the sandbox or Wi-Fi. With `MOCK_MODE=false`, `BOC_STORY=overlay` and `JINIUS_STORY=overlay` make real calls
but keep the demo story's numbers, so the pitch holds on live APIs.

## Architecture

```
web (Next.js, EN/EL) ─┐                        ┌─ Bank of Cyprus sandbox (PSD2 + B2B)
iOS app (SwiftUI)  ───┼─► api (FastAPI) ───────┼─ Jinius integration API
partner portals ──────┘     │   │              ├─ JCC (mock / test gateway)
                            │   └─ /metrics    ├─ Nicosia open data (snapshot)
                       Postgres                └─ a language model (optional, any provider)
                    (audit_log append-only)
```

- One FastAPI back end serves the web app, the iOS app and the partner portals. 35 router modules, 173 endpoints.
- The forecast engine (Holt-Winters on card sales, recurring costs, Cypriot calendar) feeds the helpers. Every
  helper action is a proposal → the owner approves → it executes → it is audited.
- Postgres holds connections, proposals, plan adjustments, workspace state and the append-only `audit_log`
  (enforced by a database trigger).

Diagrams: [docs/system-map.md](docs/system-map.md) (the whole system, the demo story, the approval chain).
Detail: [docs/architecture.md](docs/architecture.md). Endpoints: [docs/api-reference.md](docs/api-reference.md).

## iOS app

`ios/` is a native SwiftUI client of the same API (Swift 6, Swift Charts, voice in Greek and English, no
third-party packages). It has parity with the web app.

```bash
docker compose up -d                       # the API on http://localhost:8000
brew install xcodegen                      # once
cd ios && xcodegen generate && open Pyxis.xcodeproj   # run on an iPhone simulator
```

- **Simulator:** reaches the Mac's `localhost` directly.
- **Real iPhone:** set your own signing team, then point Settings → Pyxis server at an address the phone can reach
  (HTTPS, or plain HTTP to a local-network host such as `http://<your-mac>.local:8000`: `Info.plist` sets
  `NSAllowsLocalNetworking`). `CORS_ORIGINS` does not matter for the app, as it is not a browser.

Details, launch arguments and deep links: [docs/ios.md](docs/ios.md).

## Tests

Measured on 28 Nov 2026:

| Suite | Count | Run |
| --- | --- | --- |
| API (pytest, needs Postgres) | **794 passed** | `cd api && DATABASE_URL=postgresql+psycopg://app:app@localhost:5432/app uv run pytest -q` (creates and uses `<db>_test`) |
| Web end to end (Playwright, desktop + mobile) | **204 tests in 26 files** | `cd web && pnpm test:e2e` (API and web running) |
| iOS unit (XCTest) | **48** | `xcodebuild ... test -only-testing:PyxisTests` |
| iOS UI (XCUITest) | **27** | `xcodebuild ... test -only-testing:PyxisUITests` (API running, after `/demo/reset`) |

Guard rails: `web/e2e/demo.spec.ts` is the 3-minute demo in a browser; `web/e2e/pages.spec.ts` audits every page
(axe accessibility + no overflow, EN/EL, before and after the plan); `api/tests/test_forecast.py` locks the demo
story. `web/e2e/live-sandbox.spec.ts` rehearses the stage path on the real BoC sandbox (opt-in with `E2E_LIVE=1`).

Checks, the same as CI:

```bash
cd api && uv run ruff check . && uv run ruff format --check . && uv run pytest -q
cd web && pnpm lint && pnpm typecheck && pnpm build
```

## CI/CD

| Workflow | When | What |
| --- | --- | --- |
| [`ci.yml`](.github/workflows/ci.yml) | Every push and pull request | Web: lint, typecheck, build. API: ruff, migrations, pytest on Postgres. End to end: starts API + web, runs Playwright |
| [`terraform.yml`](.github/workflows/terraform.yml) | Changes under `deploy/terraform/` | `fmt`, `validate`, `terraform test` (mocked providers), tflint |
| [`deploy-azure.yml`](.github/workflows/deploy-azure.yml) | Push to `main`, manual | CI, then Terraform plan/apply and image push to Azure Container Apps. **Off** until `AZURE_DEPLOY_ENABLED=true` |

## Monitoring and logs

- **Metrics:** the API serves Prometheus metrics at `GET /metrics` (requests, latency, integration calls, helper
  proposals, assistant and AI metrics). Prometheus scrapes it, plus Postgres and blackbox probes. Grafana has two
  provisioned dashboards (*Pyxis* and *Pyxis · AI*). Alertmanager routes alerts (Slack or email when configured).
  See [docs/monitoring.md](docs/monitoring.md).
- **Logs:** with `LOG_FORMAT=json` (the compose default) the API writes one JSON line per event with a
  `request_id` (returned as `X-Request-ID`). Filebeat ships them to Elasticsearch; Kibana has saved searches.
  See [docs/logging.md](docs/logging.md).

## Security

Proposals only, the owner approves every action, and the audit log is append-only in the database. Read-only
consent, no bank tokens stored, CSRF origin check, request size limits, security headers, a lock against double
payments, CSV formula guard, signed and replay-safe webhooks, and an allow-list for the iOS assistant's actions.
Threat model, findings A1–A24 and the production checklist: [docs/security.md](docs/security.md).

## Deployment

Nothing is deployed and nothing that costs money is started without the owner's go-ahead.

- **Azure Container Apps** (Terraform in `deploy/terraform/azure/`, GitHub Actions with OIDC):
  [docs/deploy-azure.md](docs/deploy-azure.md). Written and tested, not applied.
- **Single VM** (AWS Lightsail, `deploy/compose.prod.yml`: Caddy HTTPS + web + api + Postgres):
  [docs/deploy.md](docs/deploy.md).

## Pitch

- The deck: http://localhost:3000/pitch (source `web/app/pitch/deck.tsx`), and as PowerPoint and PDF in
  [`docs/pitch/`](docs/pitch/) (`Pyxis-pitch.pptx`, `Pyxis-pitch.pdf`; generated by
  [`docs/pitch/source/`](docs/pitch/source/README.md)).
- The 4-minute talk word for word: [docs/pitch-deck.md](docs/pitch-deck.md). Run sheet: [docs/demo-script.md](docs/demo-script.md).
  Judges' questions: [docs/qa-prep.md](docs/qa-prep.md).
- Demo video (web and iPhone side by side): re-record with `scripts/demo-video/run.sh`
  ([scripts/demo-video/README.md](scripts/demo-video/README.md)). The video file is kept out of git.

## Develop

Prereqs: Docker, Node 26+, pnpm, [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d db                       # Postgres on :5432
cd api && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload          # http://localhost:8000
cd ../web && pnpm install && pnpm dev         # http://localhost:3000
```

All settings come from environment variables; see [`.env.example`](.env.example) for every one with a comment.

| Variable | Default | Meaning |
| --- | --- | --- |
| `MOCK_MODE` | `true` | Demo data for every integration (no network calls to BoC or Jinius) |
| `DEMO_TODAY` | `2026-11-27` | As-of date while a workspace shows demo data |
| `BOC_CLIENT_ID` / `BOC_CLIENT_SECRET` | | BoC sandbox app (with `MOCK_MODE=false`) |
| `BOC_STORY` / `JINIUS_STORY` | `overlay` | Real calls with the demo story on top, or `off` for the partner's own data |
| `JINIUS_CLIENT_ID` / `JINIUS_CLIENT_SECRET` | | Jinius integration environment |
| `JCC_MODE` | `mock` | `test` uses JCC's test gateway |
| `ASSISTANT_ENGINE` / `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_TIMEOUT_S` | `rules` | `llm` lets a language model answer Ask Pyxis ([providers](docs/assistant-api.md#language-models-assistant_enginellm)) |
| `PARTNER_BOC_KEY` / `PARTNER_JINIUS_KEY` | dev keys in mock mode | Partner API keys |
| `SMART_CITY_SIGNAL` | `true` | Apply Nicosia events to the forecast |
| `LOG_FORMAT`, `METRICS_TOKEN`, `PYXIS_LOGGING` | | Logs and monitoring |

Repository layout:

```
api/        FastAPI back end: integrations, demo scenario, forecast, helpers, assistant, partner API, audit
web/        Next.js front end (EN/EL), pitch deck at /pitch, partner portals, Playwright e2e
ios/        Native iOS app (SwiftUI, EN/EL, voice), a client of the same API
deploy/     Monitoring and logging stacks, Azure Terraform, production compose (Caddy), server scripts
scripts/    demo-video: the side-by-side web + iPhone recording
docs/       Everything below
```

## Documentation index

| Doc | What's in it |
| --- | --- |
| [CONCEPT.md](CONCEPT.md) | The product concept and the 3-minute demo story |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | What was built during the hackathon, by day and area |
| [docs/system-map.md](docs/system-map.md) | Mermaid diagrams: the whole system, the demo story, the approval chain, data sources |
| [docs/architecture.md](docs/architecture.md) | Components, data model, forecast, helper loop, money movement, modes, i18n, accessibility, observability |
| [docs/api-reference.md](docs/api-reference.md) | Every endpoint by group, with a link to its doc |
| [docs/core-api.md](docs/core-api.md) | Health, bank connection, forecast, proposals and helpers, audit, cash flow, ledger, profile, brief, alerts, reports, financing |
| [docs/personal-api.md](docs/personal-api.md) | Personal finance API (`/personal`) |
| [docs/offers-api.md](docs/offers-api.md) | Offers, cost cuts and account type (`/offers`) |
| [docs/transactions-api.md](docs/transactions-api.md) | All transactions, categories and rules (`/transactions`) |
| [docs/value-api.md](docs/value-api.md) | Money Pyxis found you (`/value`) |
| [docs/assistant-api.md](docs/assistant-api.md) | Ask Pyxis (`/assistant`): engines, tools, actions |
| [docs/banking-api.md](docs/banking-api.md) | Banking actions (`/banking`): payroll, utilities, e-invoices, funds check |
| [docs/inventory-api.md](docs/inventory-api.md) | Inventory (`/inventory`) |
| [docs/jcc-api.md](docs/jcc-api.md) | JCC pay links and the mock gateway (`/jcc`) |
| [docs/staff-api.md](docs/staff-api.md) | Staff accounts (`/staff`) |
| [docs/partner-api.md](docs/partner-api.md) | Partner API for Bank of Cyprus and Jinius (`/partner/v1`), webhooks |
| [docs/smart-loans-and-partner-apis.md](docs/smart-loans-and-partner-apis.md) | Smart loans, pre-approval, funding advisor and the partner API spec |
| [docs/growth-plan.md](docs/growth-plan.md) | The growth plan: from closing the gap to growing out of it |
| [docs/guided-plans.md](docs/guided-plans.md) | Guided step-by-step plans (`/plans`) |
| [docs/own-data.md](docs/own-data.md) | Data sources per workspace and statement import |
| [docs/smart-nicosia.md](docs/smart-nicosia.md) | Smart Nicosia: data, signals, city features |
| [docs/boc-api-reference.md](docs/boc-api-reference.md) | What we learned about the BoC PSD2 and B2B APIs |
| [docs/api-notes.md](docs/api-notes.md) | Real sandbox and Jinius requests and responses that worked |
| [docs/jinius-api-reference.md](docs/jinius-api-reference.md) | Our summary of the Jinius Integrations API v3 |
| [docs/jinius-setup.md](docs/jinius-setup.md) | Getting Jinius integration credentials |
| [docs/api-landscape.md](docs/api-landscape.md) | Every API and dataset the prize-givers offer, and what we used |
| [docs/ios.md](docs/ios.md) | The iOS app: build, run, test, launch arguments, parity |
| [docs/monitoring.md](docs/monitoring.md) | Prometheus, Alertmanager, Grafana, alerts, SLOs |
| [docs/logging.md](docs/logging.md) | Elasticsearch, Kibana, Filebeat, log fields, saved searches |
| [docs/security.md](docs/security.md) | Threat model, approval chain, consent, AI safety, privacy, findings, production checklist |
| [docs/deploy-azure.md](docs/deploy-azure.md) | Azure Container Apps with Terraform and GitHub Actions; moving to a new repo |
| [docs/deploy.md](docs/deploy.md) | Single-VM deploy (Lightsail) with HTTPS |
| [docs/demo-script.md](docs/demo-script.md) | Pitch-day run sheet, demo click by click, fallbacks, live sandbox variant |
| [docs/pitch-deck.md](docs/pitch-deck.md) | The 4-minute pitch, word for word (source of truth) |
| [docs/pitch-brief.md](docs/pitch-brief.md) | One-page pitch brief |
| [docs/pitch.md](docs/pitch.md) | Superseded: points to the current pitch docs |
| [docs/qa-prep.md](docs/qa-prep.md) | The judges' likely questions and our answers |
| [docs/evaluation.md](docs/evaluation.md) | How Pyxis meets the evaluation criteria |
| [docs/winning-plan.md](docs/winning-plan.md) | Criteria → product → pitch |
| [docs/why-boc-and-jinius.md](docs/why-boc-and-jinius.md) | Why Bank of Cyprus and Jinius need Pyxis |
| [docs/ROADMAP.md](docs/ROADMAP.md) | From hackathon to product: phases, business model, risks |
| [docs/ideas.md](docs/ideas.md) | What to build next, by client |
| [docs/plain-words.md](docs/plain-words.md) | The words Pyxis uses with owners (EN/EL) |
| [docs/ux-audit.md](docs/ux-audit.md) | UI/UX audit: findings and fixes |
| [docs/brand/narrative.md](docs/brand/narrative.md) | Why "Pyxis": the compass constellation, the story, taglines |
| [docs/brand/identity.md](docs/brand/identity.md) | Logo, colours and type |
| [docs/brand/logo-sources.md](docs/brand/logo-sources.md) | Credits for the images the logo was traced from |
| [docs/brand/naming.md](docs/brand/naming.md) | How the name was chosen |
| [scripts/demo-video/README.md](scripts/demo-video/README.md) | Re-recording the demo video |
| [docs/pitch/source/README.md](docs/pitch/source/README.md) | Rebuilding the PowerPoint from the web deck |

Sample statements for the upload: [`docs/samples/`](docs/samples/). Screenshots: [`docs/screenshots/`](docs/screenshots/).

## About the name

Pyxis is the constellation of the mariner's compass, drawn by Nicolas-Louis de Lacaille in the 1750s beside Argo,
the ship of the Argonauts. Here the business is the voyage and the owner is the captain; Pyxis is the compass on
board, built from the business's own data. It shows the way, and the owner decides. In Greek, *η Pyxis* (Πυξίς).

## Licence and credits

Code, designs and docs: [CC BY-SA 4.0](LICENSE), as the hackathon rules require. Demo data is fictional: names,
IBANs and invoices are invented.

- **Fonts:** Commissioner (web UI, via `next/font`, SIL Open Font License 1.1). DejaVu Sans in the PDF reports
  (Bitstream Vera licence; `api/app/reports_pdf/fonts/LICENSE-DejaVu.txt`). The iOS app uses the system font.
- **Logo:** traced by hand from public-domain, CC0 and CC BY-SA images; full credits in
  [docs/brand/logo-sources.md](docs/brand/logo-sources.md).
- **Open data:** Nicosia Municipality (Δήμος Λευκωσίας) via data.gov.cy; Cyprus Department of Meteorology
  5-day point forecast; traffic alerts from the National Access Point (traffic4cyprus.org.cy); nextbike Nicosia
  stations and Cyprus public-transport bus stops, all CC BY 4.0 (snapshot and links in
  `api/data/nicosia_open_data.json`). Footfall indexes and the planned works are sample data, labelled as such.
- **Dependencies** keep their own licences: Next.js, React, Tailwind CSS, shadcn/ui, Base UI, Recharts,
  FastAPI, SQLAlchemy, Alembic, Pydantic and the Anthropic SDK (MIT); lucide icons (ISC); statsmodels, segno,
  httpx and uvicorn (BSD-3-Clause); reportlab (BSD); psycopg (LGPL-3.0); Playwright (Apache-2.0); axe-core
  (MPL-2.0); prometheus_client (Apache-2.0). Monitoring and logging images (Prometheus, Grafana, Elastic) run as
  separate containers under their own licences.
