# Architecture

Tameio is a single-tenant web app: a Next.js front end, a FastAPI back end, Postgres, and
integrations behind interfaces that can switch to demo data (`MOCK_MODE`).

```mermaid
flowchart LR
  subgraph Browser
    UI[Next.js app<br/>EN / EL]
  end
  subgraph VM["Lightsail VM (docker compose)"]
    Caddy[Caddy<br/>HTTPS, /api routing]
    Web[web: Next.js standalone]
    API[api: FastAPI]
    DB[(Postgres<br/>connections, proposals,<br/>plan, audit_log)]
  end
  BoC[Bank of Cyprus sandbox<br/>PSD2 AIS + payments<br/>B2B mass payments<br/>signing simulation]
  Jinius[Jinius<br/>invoices, bills, sales]
  Data[(api/data<br/>VAT calendar,<br/>Nicosia footfall)]

  UI -->|https| Caddy
  Caddy -->|/| Web
  Caddy -->|/api/*| API
  API --> DB
  API -->|BankClient| BoC
  API -->|JiniusClient| Jinius
  API --> Data
```

## Back end (`api/`)

| Module | Job |
| --- | --- |
| `app/integrations/bank/` | `BankClient` interface; `BocSandboxClient` (real sandbox calls); `MockBankClient` (demo scenario) |
| `app/integrations/jinius/` | `JiniusClient` interface; `MockJiniusClient`; `JiniusApiClient` stub until the API contract arrives |
| `app/integrations/factory.py` | The only place that reads `MOCK_MODE` and picks mock vs real |
| `app/demo/scenario.py` | Maria's bakery: deterministic history, invoices, bills, sales relative to `DEMO_TODAY` |
| `app/forecast/engine.py` | Pure 90-day forecast (see below) |
| `app/forecast/service.py` | Gathers inputs from integrations + approved plan adjustments, runs the engine |
| `app/signals/smart_nicosia.py` | Footfall events → expected-sales multipliers |
| `app/agents/` | Collections, Payments, Compliance, Financing agents + the orchestrator |
| `app/routers/` | HTTP endpoints: `/bank`, `/forecast`, `/proposals`, `/agents/run`, `/audit`, `/demo/reset`, and one router per page: `/cashflow` (+ what-ifs), `/ledger`, `/agents/{summary,history,messages}`, `/afford/check` (stateless), `/reports`, `/financing`, `/brief` (+ `email.txt`), `/profile` (+ consent, export), `/alerts` |
| `app/brief.py` | Deterministic bilingual weekly brief composer |
| `app/audit.py` | Append-only audit entries, secrets redacted |

### Data model

| Table | Holds |
| --- | --- |
| `bank_connections` | BoC subscription (consent) id, status, shared account ids. No tokens are stored. |
| `proposals` | What an agent proposes: bilingual title/rationale, simulated impact, payload, status, result |
| `plan_adjustments` | Changes to the cash plan: from executed proposals (`source=agent`: bill moved, invoice chased, bills paid, loan and its repayments) or the owner's what-ifs (`source=user`: invoice date, bill date, one-off). The forecast applies all active rows, oldest first |
| `business_profile` | One row: business details, language, cash safety buffer, weekly brief and alert preferences |
| `audit_log` | Every action by the owner, an agent or the system, with Greek summaries |

Money is integer cents (EUR) everywhere. Dates from BoC (`dd/mm/yyyy`) are converted at the edge.

## The forecast

`build_forecast()` returns a daily balance path for 90 days plus the events that explain it:

1. **Trading revenue:** Holt-Winters (statsmodels, weekly multiplicative seasonality) fitted on daily
   card settlements after removing a sector monthly profile, then re-applied per target month.
   Cash deposits follow the historical cash/card ratio. Smart Nicosia footfall multiplies expected sales.
2. **Recurring costs:** detected from history by counterparty: monthly items seen in ≥ 3 months,
   weekly and bi-weekly supplier runs. An occurrence already covered by an open bill is skipped.
3. **Cypriot calendar:** 13th salary in December; VAT due on the 10th of the second month after the
   quarter, estimated from the business's own effective VAT rate in past quarters.
4. **Receivables:** open invoices land on due date + that customer's median delay.
   Overdue invoices count as *at risk* (excluded) until a reminder is approved.
5. **Bills:** on their due date, or the date the owner approved moving them to.

The fitted revenue model is cached, so agents can simulate dozens of plans in ~0.1 s.

## The agent loop

```mermaid
sequenceDiagram
  participant O as Owner
  participant UI
  participant Orc as Orchestrator
  participant A as Agents
  participant F as Forecast
  participant Bank as BoC
  UI->>Orc: POST /agents/run
  Orc->>F: forecast under the current plan
  Orc->>A: propose(context)
  A-->>Orc: drafts (+ the plan changes they imply)
  Orc->>F: simulate each draft → impact on the lowest balance
  Orc-->>UI: proposals (status: proposed)
  O->>UI: Approve
  UI->>Orc: POST /proposals/{id}/approve
  Orc->>Orc: audit "approved"
  Orc->>A: execute (send reminder / submit B2B batch / loan decision)
  A->>Bank: sign batch → POST /v1/massPayments
  Orc->>Orc: store plan adjustments, audit "executed"
  Orc->>A: re-run (financing offer appears if a gap remains)
```

Rules the orchestrator enforces:
- Nothing executes without an explicit approval. Approving a proposal twice returns 409.
- A draft is never duplicated (`dedupe_key`), and dismissed proposals aren't proposed again.
- The financing offer only appears once every helpful action has been decided, and it is resized
  (old offers expire) whenever the plan changes.
- Failures are recorded on the proposal and in the audit log, never swallowed.

## Front end (`web/`)

- `components/dashboard.tsx` holds the page state: connection, forecast, proposals, audit refresh.
- `components/forecast-hero.tsx` + `forecast-chart.tsx`: the headline sentence and the chart (Recharts,
  area split at zero, dashed "without the plan" line, table view for accessibility).
- `components/plan-panel.tsx`, `financing-offer.tsx`, `audit-panel.tsx`, `signal-strip.tsx`.
- `lib/i18n.tsx` + `lib/messages/{en,el}.ts`: every string in English and Greek.
- `components/app-shell.tsx`: header (alerts bell, language), sidebar navigation (a menu on small
  screens), footer; shares the bank connection with every page and gates pages that need it.
- One folder per page under `components/` (`cashflow/`, `ledger/`, `agents/`, `afford/`, `reports/`,
  `financing/`, `brief/`, `settings/`, `alerts/`), each with its own `lib/<page>-api.ts` and
  `lib/messages/pages/<page>.ts` (EN + EL), so pages stay independent.
- Pages listen for the `tameio:reset` event (demo reset) and the bell for `tameio:alerts-refresh`.
- `app/pitch/`: the pitch deck, served by the app itself.

## Modes

| | `MOCK_MODE=true` | `MOCK_MODE=false` |
| --- | --- | --- |
| Bank | Demo scenario | BoC sandbox (OAuth, consent redirect, real calls) |
| Jinius | Demo scenario | `JiniusApiClient` (stub until the contract is shared) |
| Today | `DEMO_TODAY` (27 Nov 2026) | Real date |
| `/demo/reset` | Allowed | 403 |
