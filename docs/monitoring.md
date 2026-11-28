# Monitoring and observability

This guide shows how to see what Pyxis is doing and when it goes wrong. It covers:

- whether the app is up and fast;
- whether the Bank of Cyprus, Jinius and JCC calls work;
- whether payments and suggestions go through;
- how the AI assistant answers;
- how people respond to it.

| Signal | Tool | Answers |
| --- | --- | --- |
| **Metrics** | Prometheus, `/metrics` on the API | How many, how fast, how often it fails. Over time, with alerts |
| **Dashboards** | Grafana, "Pyxis" and "Pyxis · AI" | The metrics at a glance, in plain words |
| **Alerts** | Prometheus rules → Alertmanager | Tell someone when something is wrong for long enough to matter |
| **Health checks** | `GET /health`, `GET /integrations`, blackbox probes | Is it up right now, and which integrations are live |
| **Logs** | Elasticsearch + Kibana (Filebeat), or `docker compose logs`. See [logging.md](logging.md) | What happened on one request (errors, fallbacks), by request id |
| **Audit trail** | `audit_log` table, `GET /audit`, the activity panel in the app | Who did what to the money: every proposal, approval and payment, append-only |

The stack **starts with the app**: `docker compose up -d` brings up the app, this monitoring stack
and the log stack ([logging.md](logging.md)). `docker compose up -d db api web` still starts only
the app. There is no distributed tracing. See [Next steps](#next-steps).

## How it fits together

```mermaid
flowchart LR
  subgraph app [Pyxis]
    web[web :3000]
    api[api :8000<br/>/metrics, /health]
    db[(Postgres)]
  end
  subgraph mon [Monitoring]
    prom[Prometheus :9090<br/>scrape every 15 s, 7 days, alert rules]
    am[Alertmanager :9093]
    log[alert-logger<br/>JSON lines]
    graf[Grafana :3001<br/>Pyxis, Pyxis · AI]
    pgx[postgres-exporter]
    bb[blackbox-exporter]
  end
  api -- metrics --> prom
  db --> pgx --> prom
  bb -- GET / --> web
  bb -- GET /health --> api
  bb --> prom
  prom -- firing alerts --> am --> log
  am -. optional .-> slack[Slack / email]
  graf -- PromQL --> prom
```

## Start and stop

From the repo root. The root `docker-compose.yml` includes `deploy/monitoring/compose.yml` and
`deploy/logging/compose.on.yml`, so one command starts everything:

```bash
docker compose up -d --build              # app + monitoring + logging
docker compose up -d --build db api web   # only the app
PYXIS_LOGGING=off docker compose up -d    # app + monitoring, without Elasticsearch and Kibana
```

Containers that are already up and unchanged stay as they are.

| What | URL | Sign-in |
| --- | --- | --- |
| Grafana: the "Pyxis" home dashboard, and "Pyxis · AI" | http://localhost:3001 (`/d/pyxis`, `/d/pyxis-ai`) | Anyone can view. Sign in as `admin` to edit. The password is `GRAFANA_ADMIN_PASSWORD` from `.env`, or `admin` when that is empty |
| Prometheus (targets, alerts, ad-hoc queries) | http://localhost:9090 (`/targets`, `/alerts`, `/graph`) | none |
| Alertmanager (what's firing, silences) | http://localhost:9093 | none |
| Raw API metrics | http://localhost:8000/metrics | None locally (see [Production](#production)) |

Every port is bound to `127.0.0.1`, so nothing is reachable from other machines. If a port is
taken, change it with `GRAFANA_PORT`, `PROMETHEUS_PORT` or `ALERTMANAGER_PORT` in `.env` (the app's
are `API_PORT`, `WEB_PORT` and `DB_PORT`).

- **Stop monitoring and keep the app running:**
  `docker compose stop prometheus alertmanager alert-logger grafana postgres-exporter blackbox-exporter`
- **Delete the metrics history:**
  `docker volume rm boc-hackathon_prometheus-data boc-hackathon_grafana-data boc-hackathon_alertmanager-data`.
  The prefix is your compose project name.
- **Never run `docker compose down -v`** unless you also want to delete the app's database
  volume (`pgdata`).

| Service | Image | Job |
| --- | --- | --- |
| prometheus | `prom/prometheus:v3.16.0` | Scrapes every 15 s, keeps 7 days, evaluates the alert rules |
| alertmanager | `prom/alertmanager:v0.35.1` | Groups alerts and sends them to the receivers |
| alert-logger | `python:3.12.16-slim` | The default receiver: prints each alert as one JSON line |
| grafana | `grafana/grafana:13.3.2` | The two dashboards, provisioned from files (read-only in the UI) |
| postgres-exporter | `prometheuscommunity/postgres-exporter:v0.21.1` | Database up, connections, transactions |
| blackbox-exporter | `prom/blackbox-exporter:v0.29.1` | Checks from outside that `web:3000/` and `api:8000/health` answer |

Files live in `deploy/monitoring/`:

- `compose.yml` (included by the root `docker-compose.yml`)
- `prometheus/prometheus.yml` and `prometheus/alerts.yml`
- `alertmanager/`
- `grafana/provisioning/` and `grafana/dashboards/*.json`
- `grafana/gen_ai_dashboard.py`
- `blackbox/`
- `alert-logger/`

The metrics are defined in `api/app/metrics.py`.

## Dashboard "Pyxis": the app, integrations and money

**Is everything up?**
- **API / API /health probe / Web app probe / Database**: green UP or red DOWN. "API" means
  Prometheus can read the API's metrics. The probes load the page the way a browser would.
- **DB connections**: how many connections are open to the app database.
- **Requests in flight**: requests the API is working on right now. It should stay close to 0.
  If it keeps climbing, something is stuck, often a slow bank call.

**API traffic**
- **Request rate by route**: requests per second for each API route, top 10. Routes are shown as
  templates (`/proposals/{proposal_id}/approve`), never with real ids.
- **Error rate**: the share of requests that failed. A 5xx means a bug or a service that is down.
  A 4xx means the request was refused, for example "no bank connected yet", and some 4xx is
  normal.
- **Latency p50 / p95**: half of the requests are faster than p50, and 95% are faster than p95.
- **Slowest routes p95**: the five slowest routes.

**Integrations (BoC, Jinius, JCC)**
- **Calls by provider and mode**: calls per second to each provider. `mock` means demo fixtures
  (MOCK_MODE). `live` means real calls to the BoC sandbox or the Jinius integration environment.
- **Failed calls by provider**: calls that ended in `error` or `timeout`.
- **Call latency p95 by provider**: how long the slow calls take.
- **Token requests**: OAuth sign-ins to BoC and Jinius. Any `error` means the client id or secret
  is wrong, or the provider is down.
- **Top operations**: which calls are made most (`list_transactions`, `submit_bulk_payment`, ...).

**Business**
- **Payments sent by kind and outcome**: supplier batches (`mass_payment`), `payroll`, `bill`,
  `standing_order` and `city_fee`. `ok` means the bank accepted it. `rejected` means the bank
  refused it. `error` or `timeout` means it failed on the way. Anything other than `ok` needs a
  look.
- **Proposals by agent and event**: agent suggestions by agent (payments, collections,
  compliance, financing, ...), counted as `created`, `approved`, `dismissed`, `executed` and
  `failed`.
- **Forecast runs and duration**: how often the 90-day forecast is computed and how long one run
  takes. What-ifs and agents run it many times per page, so a high rate is normal.
- **Assistant answers by engine**: answers from the `rules` and `llm` engines. The AI
  dashboard has the detail.

**Probes and database**: how long each probe takes, connections by state (active, idle, ...),
and commits and rollbacks per second.

![The Pyxis dashboard](screenshots/monitoring-grafana.png)

## Dashboard "Pyxis · AI": questions, answers and responses

Open it from the "Pyxis · AI" link, or at `/d/pyxis-ai`. The time picker sets the range for the
totals. Pyxis's assistant has two engines:

- **rules**: offline, deterministic, always on.
- **llm**: a language model (any provider: Claude, OpenAI, Gemini, Mistral, Groq, OpenRouter, Azure
  OpenAI, or a local Ollama / LM Studio / vLLM / llama.cpp server), on when `ASSISTANT_ENGINE=llm` and the
  provider is set up ([assistant-api.md](assistant-api.md#language-models-assistant_enginellm)). If the
  model fails or takes longer than `LLM_TIMEOUT_S` (8 s), the rules engine answers instead. The model
  panels show the `provider` and `model` labels, so two providers can be compared side by side.

**Asking Pyxis: questions and answers**

| Panel | What it means | Healthy |
| --- | --- | --- |
| Questions | Questions asked in the range | |
| Answered | Share that got a real answer: not "I can't do that yet", not an error | ≥ 90% |
| Understood | Share Pyxis understood. The rest get suggestion chips instead | ≥ 85% |
| Model fell back to rules | With a model on, the share where it failed or timed out and rules answered. 0 with the rules engine | < 10% |
| Answer time p95 | 95% of answers arrive faster than this | rules < 0.5 s, hosted model < 6 s |
| Model tokens | Model tokens used in the range (input + output + cache), any provider. 0 with rules | |
| Questions per minute by engine and outcome | `answered`, `not_understood` (chips shown), `fallback` (the model failed, rules answered), `error` | Mostly `answered` |
| Answer time p50 / p95 by engine | Per engine, so a slow model doesn't hide a fast rules engine | |
| What people ask (top 12 intents) | The rules intent (`lowest_point`, `receivables`, `afford`, ...), or the first tool the model used. `unknown` = not understood | Use it to decide what to teach Pyxis next |
| Language and workspace | English vs Greek, business vs personal | |

**Language model: calls, tokens and tools by provider** (empty unless `ASSISTANT_ENGINE=llm`)

| Panel | What it means |
| --- | --- |
| Model calls per minute by provider and stop reason | `tool_use` = the model asked for data (one answer can need several calls), `end_turn` = final answer, `max_tokens` = cut off, `refusal` / `error` = it fell back. OpenAI-compatible finish reasons use the same names (`stop` → `end_turn`, `tool_calls` → `tool_use`, `length` → `max_tokens`, `content_filter` → `refusal`) |
| Model call time p50 / p95 by provider | One request to the model API. Local models are usually slower |
| Tokens per minute by provider and kind | `input`, `output`, `cache_read` (the reused system prompt, cheap), `cache_write`. From each response's `usage` (Anthropic, and `prompt_tokens` / `completion_tokens` / `cached_tokens` on OpenAI-compatible servers) |
| Tools the model used | Each tool (`forecast_summary`, `list_invoices`, ...) with `ok` or `invalid_input` (the model sent arguments the tool refused) |
| Tokens per answer | Average input + output tokens behind one model answer, which is what drives cost (a local model has no bill, but costs time) |

**How people respond to Pyxis's suggestions**

| Panel | What it means |
| --- | --- |
| Agent proposals approved (% of created, 24 h) | For each helper (payments, collections, financing, funding, ...), how many proposals the owner said yes to. Low = the helper suggests things people don't want |
| Proposals: created, approved, dismissed | The same over time. Every agent action is a proposal that waits for a yes, so this is also the audit log's rhythm |
| Personal suggestions and tips (24 h) | Savings suggestions and spending tips on the personal side: `approved` vs `dismissed` ("Not now") |

![The Pyxis · AI dashboard](screenshots/monitoring-grafana-ai.png)

To change the AI dashboard, edit `deploy/monitoring/grafana/gen_ai_dashboard.py`, then run
`python3 deploy/monitoring/grafana/gen_ai_dashboard.py deploy/monitoring/grafana/dashboards/pyxis-ai.json`
and restart Grafana. Dashboards are provisioned read-only, so changes made in the UI are lost.

## Alerts

The rules are in `deploy/monitoring/prometheus/alerts.yml`. `for:` is how long the problem must
last before the alert fires, so a short blip doesn't fire it.

| Alert | Fires when | What to do |
| --- | --- | --- |
| PyxisApiDown (critical) | The API's metrics can't be read for 1 min | `docker compose ps` and `docker compose logs api`. The app shows no data |
| PyxisWebDown (critical) | `web:3000` fails its check for 2 min | `docker compose logs web` |
| PyxisDatabaseDown (critical) | Postgres or its exporter is unreachable for 1 min | `docker compose logs db`. Nothing can be saved |
| PyxisHigh5xxRate (warning) | More than 5% of requests fail with 5xx for 5 min, while there is traffic | Find the failing route on the dashboard, then check the API logs |
| PyxisSlowApi (warning) | p95 latency is over 2 s for 10 min | Usually a slow bank or Jinius call. Check the integration latency panel |
| BocSandboxErrorRateHigh (warning) | More than 20% of live BoC calls fail for 5 min | The sandbox may be down. For a demo, switch to `MOCK_MODE=true` |
| JiniusErrorRateHigh (warning) | More than 20% of live Jinius calls fail for 5 min | Check the Jinius integration environment and the credentials |
| IntegrationTokenFailures (warning) | Any BoC or Jinius token request failed in the last 15 min | Check `BOC_CLIENT_*` / `JINIUS_CLIENT_*` in `.env` |
| PaymentsFailing (critical) | Any payment was rejected, errored or timed out in the last 15 min | Open the Agents page and the audit log. The payment may have reached the bank, so check its status before you retry |
| AssistantFallbackRateHigh (warning) | With a model on, more than 25% of questions fell back to rules for 10 min | People still get answers, but plainer ones. Check `LLM_PROVIDER`, the key (or that the local server is running), `LLM_MODEL` (does it support tools?), `LLM_TIMEOUT_S` and the "Model calls by provider and stop reason" panel |
| AssistantSlow (warning) | Answer p95 is over 6 s for 10 min | Close to the 8 s default budget (`LLM_TIMEOUT_S`), after which the model falls back. Expected with a local model; check "Model call time" and "Tokens per answer" |

When PyxisApiDown fires, the error-rate and latency alerts are muted, so one outage doesn't send
three alerts.

The alerts that matter for security (failed payments, rejected credentials, a burst of 5xx), the
audit-log queries for an incident and how to revoke each credential are in
[security.md](security.md#monitoring-and-incident-response).

### Where alerts go

By default, alerts go to the **local logger only**, so nothing leaves your machine:

```bash
docker compose logs -f alert-logger
# {"at": "...", "status": "firing", "alert": "PyxisApiDown", "severity": "critical", "summary": "The Pyxis API is not answering", ...}
```

**To add Slack or email**, put the settings in `.env`, which is never committed. Then restart
Alertmanager: `docker compose up -d alertmanager`.

```bash
# Slack: an incoming-webhook URL (Slack app -> Incoming Webhooks)
ALERT_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
ALERT_SLACK_CHANNEL=#pyxis-alerts

# Email: needs at least ALERT_EMAIL_TO and ALERT_SMTP_HOST
ALERT_EMAIL_TO=ops@example.com
ALERT_EMAIL_FROM=pyxis-alerts@example.com
ALERT_SMTP_HOST=smtp.example.com:587
ALERT_SMTP_USER=pyxis-alerts@example.com
ALERT_SMTP_PASSWORD=...
```

`deploy/monitoring/alertmanager/start.sh` adds a receiver for each one that is set, and the local
logger still receives every alert. Secrets go into files only Alertmanager can read
(`api_url_file`, `auth_password_file`), so they don't show in the config or on Alertmanager's
status page. For another kind of receiver, add it to `alertmanager.yml` the same way.

**To silence an alert** during planned work, open Alertmanager → **New silence**, match
`alertname`, and set an end time.

**To test an alert:**
1. Stop the API with `docker compose stop api`.
2. After about 1.5 minutes, PyxisApiDown shows in Prometheus `/alerts`, then in Alertmanager and
   in the logger.
3. Start it again with `docker compose start api`. The logger prints a `resolved` line.

## Service levels (targets for a pilot)

Use these as starting targets. They are proposals, not commitments made to anyone.

| What | Target | PromQL (30 days) |
| --- | --- | --- |
| API availability | 99.5% of scrapes UP | `avg_over_time(up{job="pyxis-api"}[30d])` |
| API speed | p95 < 1 s | `histogram_quantile(0.95, sum by (le) (rate(pyxis_http_request_duration_seconds_bucket[30d])))` |
| No server errors | < 0.5% of requests are 5xx | `sum(rate(pyxis_http_requests_total{status=~"5.."}[30d])) / sum(rate(pyxis_http_requests_total[30d]))` |
| Payments | 99% accepted by the bank | `sum(increase(pyxis_payments_total{outcome="ok"}[30d])) / sum(increase(pyxis_payments_total[30d]))` |
| Assistant answers | ≥ 90% answered | `sum(increase(pyxis_ai_requests_total{outcome="answered"}[30d])) / sum(increase(pyxis_ai_requests_total[30d]))` |
| Assistant speed | p95 < 3 s with a hosted model | `histogram_quantile(0.95, sum by (le) (rate(pyxis_ai_response_seconds_bucket{engine="llm"}[30d])))` |

## Useful queries

Paste these into Prometheus → Graph (http://localhost:9090/graph), or into a new Grafana panel.

```promql
# Is the BoC sandbox slow or failing right now? (by operation)
sum by (operation, outcome) (rate(pyxis_integration_calls_total{provider="boc", mode="live"}[5m]))
histogram_quantile(0.95, sum by (le, operation) (rate(pyxis_integration_call_duration_seconds_bucket{provider="boc"}[15m])))

# Which helper's suggestions do owners accept?
sum by (agent) (increase(pyxis_proposals_total{event="approved"}[7d]))
  / sum by (agent) (increase(pyxis_proposals_total{event="created"}[7d]))

# Questions Pyxis didn't understand today (what to teach it next)
sum(increase(pyxis_ai_intents_total{intent="unknown"}[24h]))

# Greek share of questions
sum(rate(pyxis_ai_requests_total{lang="el"}[1h])) / sum(rate(pyxis_ai_requests_total[1h]))

# Model tokens per day by provider and kind (cost)
sum by (provider, kind) (increase(pyxis_llm_tokens_total[24h]))

# Compare providers: p95 model call time
histogram_quantile(0.95, sum by (le, provider) (rate(pyxis_llm_call_seconds_bucket[1h])))

# Payments by kind this week
sum by (kind, outcome) (increase(pyxis_payments_total[7d]))
```

`increase()` estimates from samples, so a count can read 2.17 instead of 2. The dashboards wrap
counts in `round()`.

## The metrics

All of them are in `api/app/metrics.py`. Labels are kept to a small, fixed set: route templates,
provider and operation names, agent names, intent and tool names, and outcome words. **No ids,
amounts, IBANs, names, question text or other user data go into a label.**

| Metric | Type | Labels |
| --- | --- | --- |
| `pyxis_http_requests_total` | counter | `method`, `route` (template, or `unmatched` for unknown paths), `status` |
| `pyxis_http_request_duration_seconds` | histogram | `method`, `route` |
| `pyxis_http_requests_in_flight` | gauge | |
| `pyxis_integration_calls_total` | counter | `provider` (boc, jinius, jcc), `operation` (the client method), `mode` (mock, live), `outcome` (ok, error, timeout) |
| `pyxis_integration_call_duration_seconds` | histogram | `provider`, `operation`, `mode` |
| `pyxis_integration_token_requests_total` | counter | `provider`, `grant`, `outcome` |
| `pyxis_proposals_total` | counter | `agent`, `event` (created, approved, dismissed, executed, failed) |
| `pyxis_payments_total` | counter | `kind` (mass_payment, payroll, bill, standing_order, city_fee), `outcome` (ok, rejected, error, timeout) |
| `pyxis_forecast_computations_total`, `pyxis_forecast_duration_seconds` | counter, histogram | |
| `pyxis_assistant_answers_total` | counter | `engine` (rules, llm) |
| `pyxis_assistant_fallbacks_total` | counter | `reason` (error, timeout) |
| `pyxis_ai_requests_total` | counter | `engine`, `workspace` (business, personal), `lang` (en, el), `outcome` (answered, not_understood, fallback, error) |
| `pyxis_ai_response_seconds` | histogram | `engine`: question to answer, including tool rounds |
| `pyxis_ai_intents_total` | counter | `engine`, `intent` (the rules intent, or the model's first tool; `chat` = no tool, `unknown` = not understood) |
| `pyxis_ai_tool_calls_total` | counter | `tool`, `outcome` (ok, invalid_input) |
| `pyxis_llm_calls_total` | counter | `provider` (anthropic, openai, ollama, ...), `model`, `stop_reason` (end_turn, tool_use, max_tokens, refusal, pause_turn, error, ...) |
| `pyxis_llm_call_seconds` | histogram | `provider`, `model`: one model API request |
| `pyxis_llm_tokens_total` | counter | `provider`, `model`, `kind` (input, output, cache_read, cache_write), from the response's `usage` |
| `pyxis_suggestion_responses_total` | counter | `source` (suggestion, tip), `response` (approved, dismissed) |

**How the integration calls are counted.** `BankClient`, `JiniusClient` and `JccGateway` mix in
`MeteredClient`, which times every public `async` method of a concrete client. The mocks are
labelled `mode="mock"`, and `BocSandboxClient`, `JiniusApiClient` and `JccTestGateway` are
labelled `mode="live"`. Wrappers that only route calls to other clients (the overlay, composite,
imported and empty clients) are not counted, so each call is counted once.

**How the AI calls are counted.**
- `app/routers/assistant.py` times the whole answer and records its outcome, intent, language
  and workspace.
- `app/assistant/llm_engine.py` records each model call (provider, model, time, stop reason,
  tokens) and each tool call, for both provider kinds (Anthropic SDK and OpenAI-compatible).
- The personal suggestion and tip endpoints record approve and dismiss.

The series that a dashboard divides by start at 0 when the API starts, so a rate shows from the
first event.

`/metrics` is answered by the outermost middleware. It isn't in `/docs` or the OpenAPI schema,
gets no CORS headers, and scrapes don't count as API traffic.

### Adding a metric

1. Define it in `api/app/metrics.py` with a `pyxis_` name. Give it a unit suffix (`_seconds`,
   `_total` is added for counters) and a one-line help text in plain words.
2. Use labels with a few fixed values only. Never use an id, an amount, a name or free text: each
   new label value creates a new time series.
3. Record it at one place, using a helper like `metrics.track_payment` or `metrics.ai_answered`,
   so the call site stays one line.
4. If a dashboard divides by it, start its known label combinations at 0. See the loop at the
   bottom of the definitions.
5. Add a test in `api/tests/test_metrics.py` that reads it with
   `REGISTRY.get_sample_value(...)`.
6. Add a panel, and an alert if someone should act on it. Document both here.

## Health checks

| Endpoint | Returns | Used by |
| --- | --- | --- |
| `GET /health` | `{"status": "ok", "database": "up" or "down", "mock_mode": …}`, always 200, so the UI can show partial status | blackbox probe, Docker and Container Apps probes, CI |
| `GET /integrations` | `{"mock_mode", "bank": "demo" or "boc_sandbox", "story", "jinius": "demo", "overlay", "live" or "missing", "smart_city_signal"}` | The Settings page ("Live · demo story") and the iOS connect screen |
| `GET /bank/status` | Whether Bank of Cyprus is connected, and how many accounts the consent has | The app shell; the quickest check after "No active bank connection" |

## Logs

Logs are searchable in **Kibana** at http://localhost:5601, and in Grafana → Explore → "Pyxis
logs". The API writes one JSON object per line (`LOG_FORMAT=json` in compose) with the request id,
the route template, the status and the time, and a line for each BoC, Jinius and JCC call. The
full guide, with the fields, the saved searches and example queries, is [logging.md](logging.md).

Typical warnings:

- "LLM engine (ollama) failed, using rules: TimeoutError" (`pyxis.event : "assistant_fallback"`)
- a proposal "disappeared while executing" after a demo reset
- a Jinius token failure (`pyxis.event : "token_request" and pyxis.outcome : "error"`)

Without the log stack, read them with `docker compose logs`:

```bash
docker compose logs -f api                 # follow
docker compose logs api --since 10m | grep -iE '"level": "(warning|error)"|traceback'
docker compose logs web --since 10m
```

Logs carry no bank tokens, secrets, IBANs, amounts or request bodies. Payment details are in the
audit log, not the logs.

## Audit trail (business observability)

Metrics count things. The **audit log** records each one. Every agent proposal, approval,
execution, payment, category change and assistant turn is a row in `audit_log`: actor, action,
entity, a plain summary and details. The database enforces it as append-only, so a row can't be
updated or deleted, except by the demo reset under a dedicated setting.

- **In the app:** Cash flow → Activity ("the activity log"). It shows the newest entries with
  "Show more".
- **API:** `GET /audit?limit=100`, newest first.
- **SQL:**
  `docker compose exec db psql -U app -d app -c "select created_at, actor, action, summary from audit_log order by id desc limit 20"`.

When an alert says a payment failed, use the audit log to find which one, then check its status
at the bank before you retry.
Ready-made queries (money moved, blocked or failed payments, partner access, consent changes) are
in [security.md](security.md#monitoring-and-incident-response).

## Troubleshooting the monitoring itself

| Symptom | Cause and fix |
| --- | --- |
| Prometheus target `pyxis-api` is DOWN, but the app works | The API image predates `/metrics`. Run `docker compose up -d --build api` |
| A counter panel shows 0 right after a restart | `increase()` needs two samples. Wait one scrape (15 s) after the next event |
| Panels are blank (not even "No data") | The panel JSON is missing settings Grafana 13 expects (`mappings`, legend and tooltip). Copy them from a working panel in `pyxis.json`. The AI dashboard generator already does this |
| The AI model panels are empty | No model is on. Set `ASSISTANT_ENGINE=llm`, `LLM_PROVIDER` and its key (none for a local server) in `.env`, then rebuild the API |
| A Grafana change disappeared | The dashboards are provisioned read-only. Edit the JSON, or the generator for the AI dashboard |
| An alert never reaches Slack | Check `ALERT_SLACK_WEBHOOK_URL`, then `docker compose logs alertmanager`. The local logger always gets a copy |
| A port is already in use | Set `GRAFANA_PORT`, `PROMETHEUS_PORT` or `ALERTMANAGER_PORT` in `.env` |

## Production

Don't expose `/metrics` publicly. It shows traffic patterns and which integrations are live.

- `deploy/Caddyfile` answers `404` for `/api/metrics`, so the public site never serves it.
- If Prometheus runs next to the API (the same Docker network on the VM), scrape
  `api:8000/metrics` directly.
- If you scrape from somewhere else, set `METRICS_TOKEN` in the API's `.env`. `/metrics` then
  needs `Authorization: Bearer <token>`. Add `authorization: {credentials: "<token>"}` to the
  `pyxis-api` job in `prometheus.yml`, or use `credentials_file`.
- Set a real `GRAFANA_ADMIN_PASSWORD`, and keep the Grafana, Prometheus and Alertmanager ports on
  `127.0.0.1`. To reach them from your laptop, use an SSH tunnel
  (`ssh -L 3001:localhost:3001 ...`). Don't open them in the firewall.
- **On Azure Container Apps** (`docs/deploy-azure.md`, not deployed): the platform's Log
  Analytics workspace already collects container logs. For metrics, either run Prometheus as a
  Container App scraping `pyxis-api` inside the environment, or use Azure Monitor managed
  Prometheus. Keep `/metrics` internal or protected with `METRICS_TOKEN`.

## Next steps

- **Tracing:** add OpenTelemetry (`opentelemetry-instrumentation-fastapi` and `-httpx`) with an
  OTLP exporter to Tempo or Jaeger. That would show one request across the API, the bank and
  Jinius calls, and the model calls.
- **Logs next to metrics:** the "Pyxis logs" Elasticsearch data source is in Grafana already. A
  next step is a logs panel on the "Pyxis" dashboard, linked from the error-rate panel.
- **Web vitals:** report Next.js web-vitals (LCP, INP) to a small `/metrics/web` endpoint.
- **Mobile:** count iOS screen loads and errors through the same API endpoints, which are already
  covered by the HTTP metrics.
