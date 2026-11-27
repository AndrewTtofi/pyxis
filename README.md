# Pyxis

**Every Cypriot small business gets an AI CFO that sees its cash crunch coming 60 days early, and fixes it
with Bank of Cyprus before it happens.**

Pyxis (πυξίς, the ancient Greek box for valuables and the root of πυξίδα, "compass") connects a business's Bank of Cyprus accounts (Open Banking, PSD2) and Jinius,
forecasts 90 days of cash, and runs a small team of agents that propose how to close a shortfall:
chase overdue invoices, time supplier payments, set aside VAT, and, when a gap can't be avoided, offer a
Bank of Cyprus loan at the right moment. Nothing moves without the owner's approval, and every action is
audited.

Built for **BoC Fintech Hackathon 7.0** (Nicosia, 27–29 Nov 2026).

![Dashboard: the February cash gap in red](docs/screenshots/dashboard-en.png)

## What it does

| | Feature | How |
| --- | --- | --- |
| 1 | **Connect in 60 seconds** | BoC PSD2 consent (OAuth → subscription → accounts, balances, statements) + Jinius invoices and bills |
| 2 | **Cash-flow crystal ball** | 90-day forecast: Holt-Winters revenue model, recurring costs, receivables by customer behaviour, bills, VAT calendar, 13th salary. The gap is marked in red |
| 3 | **Autopilot agents** | *Collections* (bilingual reminders + JCC pay link), *Payments* (reschedule within terms + B2B bulk payment run), *Compliance* (VAT reserve) |
| 4 | **Just-in-time financing** | When a gap remains: "Bank of Cyprus can cover €1,500 before 17 February. Apply in one tap" |
| 5 | **Smart Nicosia signal** | City footfall (e.g. Christmas market week) adjusts expected sales |
| | **Trust layer** | Proposals need approval; append-only audit log (enforced in Postgres); revocable, capped consent; no bank tokens stored |

Everything is available in **English and Greek**.

### The app

Screenshots of every page are in [`docs/screenshots/`](docs/screenshots/).

| Page | What the owner does there |
| --- | --- |
| **Overview** `/` | The headline ("You'll be €8,897 short on 12 February"), the forecast chart, Pyxis's plan to approve, financing offer, accounts, activity |
| **Cash flow** `/cashflow` | The 90-day plan week by week, every expected payment with its source, and what-ifs ("this invoice will be paid on…", "new oven in January") that flow into every page |
| **Invoices & bills** `/invoices` | Who owes Maria and whom she owes (Jinius), late-payment ageing, how each customer usually pays, each item's status in the plan |
| **Agents** `/agents` | What each agent watches and may never do, the full history of suggestions and outcomes, the reminders it wrote |
| **Can I afford it?** `/afford` | "€6,500 oven in January?": yes / tight / not yet against the live forecast, why, and what would make it fit |
| **Reports** `/reports` | Six months month by month, where the money goes, best sales days, top customers and suppliers, key figures |
| **Financing** `/financing` | The offer with its full repayment schedule and effect, indicative Bank of Cyprus products compared, a calculator, what a lender looks at |
| **Weekly brief** `/brief` | The Monday note Pyxis sends: decisions, this week's money, late payers, what's coming |
| **Settings** `/settings` | Consent details and expiry, disconnect, business profile, cash safety buffer, alerts, data export |
| Alerts (header bell) | Shortfall, safety buffer, overdue invoices, VAT, bills due, decisions waiting, consent expiring |

## Try it

```bash
cp .env.example .env            # MOCK_MODE=true: demo data, no keys needed
docker compose up --build
```

Open http://localhost:3000 and click **Connect Bank of Cyprus**. The demo is pinned to 27 Nov 2026
(`DEMO_TODAY`), so it always tells the same story. Reset any time with
`curl -X POST localhost:8000/demo/reset`.

- The pitch deck is at http://localhost:3000/pitch (arrow keys to navigate).
- The API docs are at http://localhost:8000/docs.

## Documentation

| Doc | What's in it |
| --- | --- |
| [docs/demo-script.md](docs/demo-script.md) | The 3-minute demo, click by click, with a fallback plan |
| [docs/pitch.md](docs/pitch.md) | Pitch narrative, speaker notes, judging criteria coverage, Q&A prep |
| [docs/architecture.md](docs/architecture.md) | Components, data model, forecast method, agent loop |
| [docs/ROADMAP.md](docs/ROADMAP.md) | From hackathon to product: phases, milestones, business model |
| [docs/security.md](docs/security.md) | Security audit, threat model and controls |
| [docs/ux-audit.md](docs/ux-audit.md) | UI/UX audit: findings and fixes |
| [docs/boc-api-reference.md](docs/boc-api-reference.md) | What we learned about the BoC PSD2/B2B APIs |
| [docs/api-notes.md](docs/api-notes.md) | Real sandbox requests/responses that worked |
| [docs/deploy.md](docs/deploy.md) | Single-VM deploy (Lightsail) with HTTPS |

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
deploy/     Production compose (Caddy + web + api + Postgres), server setup and deploy scripts
docs/       Everything above
```

## Licence

[CC BY-SA 4.0](LICENSE), as the hackathon rules require. Third-party dependencies keep their own
licences (e.g. Next.js, shadcn/ui and Recharts are MIT; statsmodels is BSD-3; reportlab is BSD).
The PDF reports embed DejaVu Sans (Bitstream Vera licence, free to redistribute; see
`api/app/reports_pdf/fonts/LICENSE-DejaVu.txt`).
Demo data is fictional: names, IBANs and invoices are invented.
