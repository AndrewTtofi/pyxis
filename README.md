# Pyxis

**Every Cypriot small business gets an AI CFO that sees its cash crunch coming 60 days early, and fixes it
with Bank of Cyprus before it happens.** Built for **BoC Fintech Hackathon 7.0** (Nicosia, 27–29 Nov 2026).

![Dashboard: the February cash gap in red](docs/screenshots/dashboard-en.png)

## Quick start (60 seconds)

Needs Docker only. No keys: everything runs on demo data.

```bash
git clone https://github.com/AndrewTtofi/pyxis.git && cd pyxis
cp .env.example .env              # MOCK_MODE=true: demo data, no secrets
docker compose up -d --build      # everything: the app, monitoring and logs
docker compose up -d --build db api web   # or just the app: web :3000, api :8000, Postgres :5432
```

The full stack also starts Grafana (http://localhost:3001), Prometheus (:9090), Alertmanager (:9093),
Kibana (http://localhost:5601) and Elasticsearch (:9200), all on `127.0.0.1`
([docs/monitoring.md](docs/monitoring.md), [docs/logging.md](docs/logging.md)). The log stack needs about
2.7 GB of memory; leave it out with `PYXIS_LOGGING=off` in `.env`. Every host port can be moved (`WEB_PORT`,
`API_PORT`, `DB_PORT`, ...).

Open http://localhost:3000 and click **Try the demo** (or **Connect Bank of Cyprus**): you land on Maria's
bakery, see the February cash gap, approve the plan and take the bridge loan. The demo is pinned to
27 Nov 2026 (`DEMO_TODAY`), so it tells the same story every time. Start over with
`curl -X POST localhost:8000/demo/reset`. The pitch deck is at http://localhost:3000/pitch and the API docs at
http://localhost:8000/docs. The demo, click by click: [docs/demo-script.md](docs/demo-script.md).

**Live BoC sandbox.** Register an app on https://developer.bankofcyprus.com, put its `BOC_CLIENT_ID` and
`BOC_CLIENT_SECRET` in `.env`, set `MOCK_MODE=false` and `BOC_STORY=overlay` (real consent, account, balance
and mass-payment calls, with the demo story's invoices and bills on top), then `docker compose up -d --build`.
At the bank's login page use the sandbox test user **999999**, passcode **112233**. Details in
[docs/api-notes.md](docs/api-notes.md).

**iOS app.** With the stack running: `brew install xcodegen`, then
`cd ios && xcodegen generate && open Pyxis.xcodeproj` and run on an iPhone simulator
([docs/ios.md](docs/ios.md)).

## Features

- **Connect in 60 seconds:** BoC Open Banking (PSD2) consent, accounts, balances and statements, plus Jinius
  invoices and bills.
- **90-day cash-flow forecast:** sales model, recurring costs, who pays late, bills, VAT and the 13th salary.
  The gap is marked in red, with what-ifs ("new oven in January?").
- **Agents that propose, never act alone:** Collections (bilingual reminders with a JCC pay link), Payments
  (reschedule within terms, then one BoC bulk payment run), Compliance (VAT reserve).
- **Just-in-time financing:** when a gap remains, a Bank of Cyprus bridge loan sized and timed to close it.
- **Smart Nicosia:** city events and footfall adjust expected sales.
- **Trust:** every action needs the owner's approval and goes to an append-only audit log.
- **English and Greek** everywhere, on the web and in the native iOS app (with voice).

## Partner integrations

| Partner | Status | What Pyxis uses |
| --- | --- | --- |
| Bank of Cyprus | **Real sandbox** (PSD2 + B2B) | OAuth consent, subscription, accounts, balances, statements; supplier run via `POST /v1/massPayments` signed with the sandbox signer |
| Jinius | **Real integration environment**, in progress | Receivable and payable invoices, shops and remittance advice; features the API has no endpoint for (invites, tenders, shop) stay on the mock gateway |
| JCC | Mock gateway (JCC test gateway optional, `JCC_MODE=test`) | "Pay this invoice" links in reminders, counter QR |
| Nicosia Municipality | Real open data (data.gov.cy, CC BY 4.0) + sample footfall | Commercial streets, car parks, markets, squares, events; footfall index is sample data |
| Loan decision, VAT calendar | Mocked | Canned approval; hardcoded Cyprus VAT dates |

Every integration sits behind an interface, and `MOCK_MODE=true` falls back to local fixtures if the sandbox
or the Wi-Fi fails.

### The app

Screenshots of every page are in [`docs/screenshots/`](docs/screenshots/).

| Page | What the owner does there |
| --- | --- |
| **Overview** `/` | The headline ("You'll be €4,607 short on 12 February"), the forecast chart, Pyxis's plan to approve, financing offer, accounts, activity |
| **Cash flow** `/cashflow` | The 90-day plan week by week, every expected payment with its source, and what-ifs ("this invoice will be paid on…", "new oven in January") that flow into every page |
| **Invoices & bills** `/invoices` | Who owes Maria and whom she owes (Jinius), late-payment ageing, how each customer usually pays, each item's status in the plan |
| **Agents** `/agents` | What each agent watches and may never do, the full history of suggestions and outcomes, the reminders it wrote |
| **Can I afford it?** `/afford` | "€6,500 oven in January?": yes / tight / not yet against the live forecast, why, and what would make it fit |
| **Reports** `/reports` | Six months month by month, where the money goes, best sales days, top customers and suppliers, key figures |
| **Financing** `/financing` | The offer with its full repayment schedule and effect, indicative Bank of Cyprus products compared, a calculator, what a lender looks at |
| **Weekly brief** `/brief` | The Monday note Pyxis sends: decisions, this week's money, late payers, what's coming |
| **Settings** `/settings` | Consent details and expiry, disconnect, business profile, cash safety buffer, alerts, data export |
| Alerts (header bell) | Shortfall, safety buffer, overdue invoices, VAT, bills due, decisions waiting, consent expiring |

## Documentation

| Doc | What's in it |
| --- | --- |
| [docs/demo-script.md](docs/demo-script.md) | The 3-minute demo, click by click, with a fallback plan |
| [docs/pitch.md](docs/pitch.md) | Pitch narrative, speaker notes, judging criteria coverage, Q&A prep |
| [docs/architecture.md](docs/architecture.md) | Components, data model, forecast method, agent loop |
| [docs/ROADMAP.md](docs/ROADMAP.md) | From hackathon to product: phases, milestones, business model |
| [docs/security.md](docs/security.md) | How Pyxis keeps money and data safe: threat model, approval chain, consent, AI safety, privacy, audit findings, production checklist |
| [docs/ux-audit.md](docs/ux-audit.md) | UI/UX audit: findings and fixes |
| [docs/boc-api-reference.md](docs/boc-api-reference.md) | What we learned about the BoC PSD2/B2B APIs |
| [docs/api-notes.md](docs/api-notes.md) | Real sandbox requests/responses that worked |
| [docs/deploy-azure.md](docs/deploy-azure.md) | Azure Container Apps CI/CD (GitHub Actions + Terraform), and moving to a new repo |
| [docs/deploy.md](docs/deploy.md) | Single-VM deploy (Lightsail) with HTTPS |
| [docs/monitoring.md](docs/monitoring.md) | Monitoring and observability: Prometheus, Alertmanager, Grafana (app + AI dashboards), alerts, logs, audit trail, SLOs |
| [docs/logging.md](docs/logging.md) | Log observability: Elasticsearch, Kibana and Filebeat, the API's JSON log fields, saved searches, example queries |
| [docs/ios.md](docs/ios.md) | The native iOS app: build, run, test, API gaps |
| [docs/brand/narrative.md](docs/brand/narrative.md) | Why "Pyxis": the compass constellation, the story in EN/EL, taglines, boilerplate |

## Develop

Prereqs: Docker, Node 26+, pnpm, [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d db                       # Postgres on :5432

cd api
uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload          # http://localhost:8000

cd ../web
pnpm install && pnpm dev                      # http://localhost:3000
```

### Checks (the same as CI)

```bash
cd api && uv run ruff check . && uv run ruff format --check . && uv run pytest
cd web && pnpm lint && pnpm typecheck && pnpm build
cd web && pnpm test:e2e                       # the 3-minute demo in a browser (API + web running)
```

| Suite | Covers |
| --- | --- |
| `api/tests/test_boc_client.py` | BoC client against the documented request/response shapes: tokens, headers, consent, statements, single and mass payments |
| `api/tests/test_forecast.py` | Forecast engine and the demo story (Feb gap; actions shrink it; financing closes it) |
| `api/tests/test_agents.py` | Proposal → approve → execute → audit, dedupe, reject, reset |
| `web/e2e/demo.spec.ts` | The full demo in Chromium, desktop and mobile, English and Greek |

### iOS app

`ios/` is a native SwiftUI client of the same API (Swift 6, Swift Charts, voice in Greek and English, no
third-party packages). With the API running on `http://localhost:8000`:

```bash
cd ios && xcodegen generate && open Pyxis.xcodeproj      # or build from the command line:
xcodebuild -scheme Pyxis -destination 'platform=iOS Simulator,name=iPhone 18 Pro' build
xcodebuild -scheme Pyxis -destination 'platform=iOS Simulator,name=iPhone 18 Pro' test   # unit + demo-path UI test
```

See [docs/ios.md](docs/ios.md) for details.

### Configuration

All settings come from environment variables; see [`.env.example`](.env.example). Key ones:

| Variable | Default | Meaning |
| --- | --- | --- |
| `MOCK_MODE` | `true` | Demo data for every integration (no network calls to BoC/Jinius) |
| `DEMO_TODAY` | `2026-11-27` | As-of date for the demo scenario (mock mode only) |
| `BOC_CLIENT_ID` / `BOC_CLIENT_SECRET` / `BOC_REDIRECT_URI` | | BoC sandbox app (needed with `MOCK_MODE=false`) |
| `JINIUS_API_KEY` | | Jinius API key |
| `SMART_CITY_SIGNAL` | `true` | Apply the Nicosia footfall signal to the forecast |

## Repository layout

```
api/        FastAPI back end: integrations, demo scenario, forecast, agents, audit
web/        Next.js front end (EN/EL), pitch deck at /pitch, Playwright e2e
ios/        Native iOS app (SwiftUI, EN/EL, voice), a client of the same API
deploy/     Azure Terraform (deploy/terraform/azure/), production compose (Caddy + web + api + Postgres), server scripts
docs/       Everything above
```

## About the name

Pyxis is the constellation of the mariner's compass, drawn by Nicolas-Louis de Lacaille in the 1750s beside Argo,
the ship of the Argonauts, from stars Ptolemy had placed in its mast. Here the business is the voyage and the owner
is the captain; Pyxis is the compass on board, built from the business's own data. It shows the way, and the
owner decides. In Greek, *η Pyxis* (Πυξίς), like *η πυξίδα*.

## Licence and credits

Code, designs and docs: [CC BY-SA 4.0](LICENSE), as the hackathon rules require. Demo data is fictional: names,
IBANs and invoices are invented.

- **Fonts:** Commissioner (web UI, via `next/font`, SIL Open Font License 1.1). DejaVu Sans in the PDF reports
  (Bitstream Vera licence, free to redistribute; `api/app/reports_pdf/fonts/LICENSE-DejaVu.txt`). The iOS app
  uses the system font.
- **Logo:** traced by hand from public-domain, CC0 and CC BY-SA images (Lacaille 1763, Bode 1801, the Catalan
  Atlas 1375, the Uluburun and Met Cypriot copper ingots); full credits in
  [docs/brand/logo-sources.md](docs/brand/logo-sources.md).
- **Open data:** Nicosia Municipality (Δήμος Λευκωσίας) via data.gov.cy; Cyprus Department of Meteorology
  5-day point forecast; traffic alerts from the National Access Point (traffic4cyprus.org.cy); nextbike Nicosia
  stations and Cyprus public-transport bus stops, all CC BY 4.0 (snapshot and links in
  `api/data/nicosia_open_data.json`). Footfall indexes and the planned works are sample data, labelled as such.
- **Dependencies** keep their own licences: Next.js, React, Tailwind CSS, shadcn/ui, Base UI, Recharts,
  FastAPI, SQLAlchemy, Alembic, Pydantic and the Anthropic SDK (MIT); lucide icons (ISC); statsmodels, segno,
  httpx and uvicorn (BSD-3-Clause); reportlab (BSD); psycopg (LGPL-3.0); Playwright (Apache-2.0); axe-core
  (MPL-2.0).
