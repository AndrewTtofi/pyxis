# Architecture

Pyxis is a single-tenant app: one FastAPI back end, Postgres, and three clients that hold no business logic (the
Next.js web app, the native iOS app and the partner portals). Every integration sits behind an interface that can
switch to demo data. Diagrams: [system-map.md](system-map.md). Every endpoint: [api-reference.md](api-reference.md).

## Components

| Component | Where | Job |
| --- | --- | --- |
| Web app | `web/` (Next.js App Router, TypeScript, Tailwind + shadcn/ui, Recharts) | Business and personal pages, Ask Pyxis, statement upload, partner portals (`/partner/boc`, `/partner/jinius`), JCC pay page (`/pay/{orderId}`), staff join (`/join/{code}`), the pitch deck (`/pitch`) |
| iOS app | `ios/` (Swift 6, SwiftUI, Swift Charts, no third-party packages) | The same screens as the web, plus voice; a client of the same API ([ios.md](ios.md)) |
| API | `api/` (Python 3.12, FastAPI, SQLAlchemy, Alembic) | Integrations, forecast, helpers, assistant, partner API, audit. 35 router modules, 173 endpoints |
| Database | Postgres | All state; the audit log is append-only (a trigger blocks `UPDATE` and `DELETE`) |
| Monitoring | `deploy/monitoring/` | Prometheus, Alertmanager, Grafana, postgres-exporter, blackbox probes ([monitoring.md](monitoring.md)) |
| Logging | `deploy/logging/` | Filebeat → Elasticsearch → Kibana ([logging.md](logging.md)) |
| Deploy | `deploy/terraform/azure/`, `deploy/compose.prod.yml` | Azure Container Apps (written, not applied) or a single VM with Caddy ([deploy-azure.md](deploy-azure.md), [deploy.md](deploy.md)) |

## Back end (`api/app/`)

| Module | Job |
| --- | --- |
| `integrations/bank/` | `BankClient` interface. `BocSandboxClient` (real sandbox calls), `MockBankClient` (demo scenario), `ImportedBankClient` (uploaded statement), `overlay.py` (real calls, demo story numbers) |
| `integrations/jinius/` | `JiniusClient` interface. `JiniusApiClient` (real v3 API), `MockJiniusClient` + mock gateway, `composite.py` (real API + mock gateway for features with no endpoint + demo story), `remittance.py` (the supplier batch on Jinius) |
| `integrations/jcc/` | JCC pay links: mock gateway or JCC's test gateway (`JCC_MODE`) |
| `integrations/offers/` | Supplier offers: demo catalogue or Jinius |
| `integrations/factory.py`, `sources.py` | The only places that decide which client serves a request: the workspace's data source (demo, boc, import), else `MOCK_MODE` ([own-data.md](own-data.md)) |
| `demo/scenario.py` | Maria's bakery: deterministic history, invoices, bills and sales relative to `DEMO_TODAY` |
| `forecast/` | `engine.py` (pure 90-day forecast), `service.py` (gathers inputs and approved plan adjustments) |
| `agents/` | The helpers and the orchestrator (below) |
| `assistant/` | Ask Pyxis: `rules_engine.py`, optional `llm_engine.py` (any provider, `llm_providers.py`), shared read-only `tools.py`, intents |
| `personal/` | Personal side: scenario, budgets, goals, big goals, goal paths, interests and tips |
| `offers/`, `growth/`, `loans/`, `funding/`, `plans_guided/`, `inventory/`, `staff/`, `opportunities/`, `jinius_hub/` | Business features: cheaper suppliers, the growth plan and 12-month path, smart loans and the lender pack, cash or loan, guided plans, inventory, staff accounts, Jinius Marketplace opportunities, Jinius invites, tenders and shop |
| `signals/` | Smart Nicosia: footfall events, open data, city fees, roadworks, parking pricing, city life |
| `categorise/`, `importer/` | Transaction categories, rules and recurring detection; 1bank CSV and OFX import |
| `partner/` | Partner API: key auth, the shared `partner_item` queue, signed webhooks ([partner-api.md](partner-api.md)) |
| `actions/` | Next best moves for Home (business and personal) |
| `value.py` | Money Pyxis found you ([value-api.md](value-api.md)) |
| `reports_pdf/`, `lender_pack.py`, `brief.py` | Report, lender and city-pulse PDFs; the weekly brief |
| `audit.py` | Append-only audit entries, secrets redacted, Greek summaries |
| `locks.py` | Postgres advisory lock per money-moving item (no double payments) |
| `metrics.py`, `logs.py` | `/metrics` (Prometheus) and JSON logs with `X-Request-ID` |
| `routers/` | One router per page or feature; see [api-reference.md](api-reference.md) |

Middleware: request id + access log and metrics outermost, then a per-request data-source snapshot, security
headers, a 6 MB body limit, a CSRF origin check on writes, and CORS.

## The demo data flow: forecast → proposals → approve → execute → audit

```mermaid
sequenceDiagram
  participant O as Owner
  participant UI as Web / iOS
  participant Orc as Orchestrator
  participant A as Helpers
  participant F as Forecast
  participant Bank as BoC sandbox
  participant J as Jinius
  UI->>Orc: POST /agents/run
  Orc->>F: forecast under the current plan
  Orc->>A: propose(context)
  A-->>Orc: drafts (+ the plan changes they imply)
  Orc->>F: simulate each draft → effect on the lowest balance
  Orc-->>UI: proposals (status: proposed)
  O->>UI: Yes, do it
  UI->>Orc: POST /proposals/{id}/approve
  Orc->>Orc: lock, audit "approved"
  Orc->>A: execute
  A->>Bank: sign batch → POST /v1/massPayments
  A->>J: remittance advice, mark bills paid
  Orc->>Orc: store plan adjustments, audit "executed"
  Orc->>A: re-run (financing offer appears if a gap remains)
```

1. **Forecast.** `build_forecast()` returns a daily balance path for 90 days plus the events that explain it:
   - Trading revenue: Holt-Winters (statsmodels, weekly seasonality) on daily card settlements after removing a
     monthly sector profile; cash deposits follow the cash/card ratio; Smart Nicosia events multiply expected sales.
   - Recurring costs detected from history (monthly items seen in 3+ months, weekly and bi-weekly supplier runs).
   - Cypriot calendar: 13th salary in December; VAT on the 10th of the second month after the quarter.
   - Receivables land on due date + that customer's median delay; overdue ones count as at risk until chased.
   - Bills on their due date, or the date the owner approved moving them to.
   - The fitted model is cached, so the orchestrator can simulate dozens of plans in about 0.1 s.
2. **Proposals.** Each helper drafts proposals with bilingual text, a payload and the plan adjustments they imply.
   The orchestrator simulates each one and stores its effect on the gap.
3. **Approve.** Only an explicit `POST /proposals/{id}/approve` runs anything. A second approval returns 409.
4. **Execute.** The helper calls the bank, Jinius or JCC. Failures are stored on the proposal and audited.
5. **Audit.** Every step (proposed, approved, rejected, executed, failed) is a row in `audit_log`.

Rules the orchestrator enforces: nothing runs without approval; a draft is never duplicated (`dedupe_key`);
dismissed proposals are not proposed again; the financing offer appears only after every helpful action has been
decided, and it is resized (old offers expire) whenever the plan changes.

## The helpers (agents)

| Helper (in the app) | Code | Watches | May do (after a yes) |
| --- | --- | --- | --- |
| Getting you paid (Collections) | `agents/collections.py` | Overdue Jinius invoices | Queue a bilingual reminder with a JCC pay link |
| Paying your bills (Payments) | `agents/payments.py` | Supplier bills against the forecast | Move bills within terms; pay them as one BoC B2B mass payment; reflect it on Jinius |
| Tax and VAT (Compliance) | `agents/compliance.py` | VAT deadlines | Set the VAT amount aside |
| Loans (Financing) | `agents/financing.py` | A gap left after the free fixes | Offer a BoC bridge loan sized and timed to the gap (decision mocked) |
| Cheaper suppliers (Procurement) | `agents/procurement.py` | What the business buys | List same-quality cheaper offers; ask for prices through Jinius Tenders |
| Money to grow (Funding) | `agents/funding.py` | Big purchases and hiring | Propose cash or a loan so cash keeps working |
| Banking actions | `agents/banking.py` | Payroll, utilities, e-invoices, a pending batch | Pay payroll, pay a utility bill, send an e-invoice, hold a batch |

Procurement, Funding and banking actions are worked out on request and never join `/agents/run`, so the demo plan
and its numbers stay fixed. Banking actions create and approve the proposal in one tap
(`orchestrator.create_and_approve`), still audited as proposed by the helper and approved by the owner.

**Ask Pyxis** uses the same read-only tools in both engines. An action it suggests is a button that calls an
existing endpoint, so it goes through the same approval. A language model (`ASSISTANT_ENGINE=llm`: Claude,
OpenAI, Gemini, Mistral, Groq, OpenRouter, Azure OpenAI, or a local Ollama / LM Studio / vLLM / llama.cpp server)
has an 8-second timeout (`LLM_TIMEOUT_S`) and falls back to the rules engine ([assistant-api.md](assistant-api.md#language-models-assistant_enginellm)).

## Where money moves

Every one of these needs the owner's tap, takes a lock on the item (`locks.hold`, 409 if the same item is already
being sent) and is audited.

| Action | Endpoint | Rail |
| --- | --- | --- |
| Supplier run | `POST /proposals/{id}/approve` (Payments) | BoC `POST /v1/massPayments` after the sandbox signer; Jinius remittance advice (or `JINIUS_REMITTANCE_MODE=pay`) |
| Hold a batch | `POST /banking/hold/{id}` | BoC `DELETE /v1/b2bPayments/{id}` |
| Payroll | `POST /banking/payroll/{date}` | BoC `groupPayments` |
| Utility bill | `POST /banking/utilities/{id}/pay`, `POST /personal/bills/{id}/pay` | BoC mass payment with the biller's company code |
| Standing order to savings | `POST /personal/goals/{id}/standing-order`, goal-path steps | BoC `standingOrder/initiate` |
| City fee | `POST /city/fees/{id}/pay` | BoC mass payment |
| Customer card payment | `/jcc/pay/{order}`, `POST /jcc/orders/{id}/refund` | JCC mock or test gateway |
| Loan | `POST /loans/applications`, `POST /financing/growth/apply` | Partner queue; a BoC officer (or the demo auto-decision) decides |
| Marketplace instalments | `POST /marketplace/checkout` | BoC instalment loan through the partner queue (instant decision on demo data); the seller is paid upfront |
| Investment order | `POST /personal/invest/orders` | Simulated: the order is prepared and audited, no broker is connected |

## Integrations and modes

| | `MOCK_MODE=true` (default) | `MOCK_MODE=false`, `*_STORY=overlay` | `MOCK_MODE=false`, `*_STORY=off` |
| --- | --- | --- | --- |
| Bank | Demo scenario | Real BoC sandbox calls; demo history, invoices and bills on top | The sandbox's own data only |
| Jinius | Demo scenario + mock gateway | Real Jinius calls (token, lists, remittance validation); demo numbers shown | The legal entity's own documents |
| Jinius invites, tenders, shop | Mock gateway | Mock gateway (`JINIUS_MOCK_FEATURES`) | Mock gateway |
| JCC | Mock gateway (`JCC_MODE=mock`) | Mock, or JCC test gateway with `JCC_MODE=test` | Same |
| Today | `DEMO_TODAY` (27 Nov 2026) | `DEMO_TODAY` | Real date |
| `/demo/reset` | Allowed | Allowed | 403 |

A workspace can also use an uploaded 1bank statement (`/import`), which wins over the mode for that workspace.
Payments a statement can't make (payroll, utilities, standing orders) answer with a "needs a bank connection"
error; a Jinius feature that is neither real nor on the mock list answers 503.

## Persistence

Alembic migrations in `api/alembic/versions/`; money is integer cents (EUR) everywhere; BoC dates (`dd/mm/yyyy`)
are converted at the edge.

| Table | Holds |
| --- | --- |
| `bank_connections` | BoC subscription (consent) id, status, account ids. No tokens are stored |
| `proposals` | What a helper proposes: bilingual title and reason, simulated effect, payload, status, result |
| `plan_adjustments` | Changes to the cash plan from executed proposals or the owner's scenarios; the forecast applies them |
| `audit_log` | Every action by the owner, a helper, a partner or the system; append-only by trigger |
| `business_profile` | Business details, language, safety cushion, brief and alert preferences |
| `personal_state`, `offers_state`, `growth_state`, `jinius_state`, `jcc_state`, `inventory_state`, `staff_state` | One JSON document each for a feature's state |
| `data_source_state`, `imported_transaction` | Data source per workspace; uploaded statement lines |
| `transaction_category` | Categories the owner chose, and rules |
| `jcc_order` | Card-payment orders and their status |
| `partner_item`, `loan_quote` | Partner queues (loan applications, opportunities, orders); smart-loan quotes |
| `guided_plans` | Guided step-by-step plans |

## Front end

- `components/app-shell.tsx`: header (alerts bell, language), sidebar with the Business and Personal menus (a menu
  on small screens), footer; shares the bank connection with every page.
- One folder per page under `components/`, each with its own `lib/<page>-api.ts` and
  `lib/messages/pages/<page>.ts`, so pages stay independent.
- Pages listen for `pyxis:reset` (demo reset) and the bell for `pyxis:alerts-refresh`.
- `app/pitch/`: the deck, served by the app itself.

## Languages

- Web: `lib/i18n.tsx`, `lib/messages/{en,el}.ts` and 32 page message files; every string in English and Greek.
- iOS: `Resources/Localizable.xcstrings`; Greek voice input and output.
- API: user-facing text comes back in both languages (`title` / `title_el`, `detail` / `detail_el`), so a Greek
  question gets a Greek answer. Greek is "η Pyxis" (feminine).
- Words for owners follow [plain-words.md](plain-words.md).

## Accessibility

- `web/e2e/pages.spec.ts` runs axe on every page in English and Greek, before and after the plan, and checks for
  sideways overflow on desktop and phone widths.
- Status is always icon + colour + word, never colour alone. The forecast chart has a table view.
- Long lists are paged or use "Show more" instead of long scrolling. iOS screens adapt to larger Dynamic Type
  sizes and carry VoiceOver labels.
- Findings and fixes: [ux-audit.md](ux-audit.md).

## Observability

- `GET /metrics`: request rate, latency and errors by route template; integration calls by provider and outcome;
  proposals and approvals by helper; assistant and AI metrics (engine, fallbacks, latency). No ids or amounts in
  labels. Optional bearer token (`METRICS_TOKEN`).
- Logs: one JSON line per event (`LOG_FORMAT=json`), with `request_id` (also the `X-Request-ID` header), route,
  status, duration, and provider / operation / outcome for integration calls.
- The audit log is the business record of who did what; metrics and logs are for operators.
- Details: [monitoring.md](monitoring.md), [logging.md](logging.md), [security.md](security.md).
