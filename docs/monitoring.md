# Monitoring: Prometheus, Alertmanager, Grafana

A local monitoring stack that watches Pyxis: is the app up, is it fast, are the Bank of Cyprus,
Jinius and JCC calls working, and are payments and agent suggestions going through. It is **off
by default**. `docker compose up` starts only the normal app (db, api, web), exactly as before.

## Start it

From the repo root, with the normal stack running or not:

```bash
docker compose up -d --build api     # once, so the API image has /metrics
docker compose -f docker-compose.yml -f deploy/monitoring/compose.yml --profile monitoring up -d
```

The second command also starts db, api and web if they are not running. Containers that are
already up stay as they are.

| What | URL | Sign-in |
| --- | --- | --- |
| Grafana, "Pyxis" dashboard (the home page) | http://localhost:3001 | Anyone can view. Sign in as `admin` to edit. The password is `GRAFANA_ADMIN_PASSWORD` from `.env`, or `admin` when that is empty |
| Prometheus (targets, alerts, queries) | http://localhost:9090 (`/targets`, `/alerts`) | none |
| Alertmanager | http://localhost:9093 | none |
| Raw API metrics | http://localhost:8000/metrics | none locally (see "Production") |

Every port is bound to `127.0.0.1`, so nothing is reachable from other machines. If a port is
taken, change it with `GRAFANA_PORT`, `PROMETHEUS_PORT` or `ALERTMANAGER_PORT` in `.env`.

Stop it with `docker compose -f docker-compose.yml -f deploy/monitoring/compose.yml --profile
monitoring stop prometheus alertmanager alert-logger grafana postgres-exporter blackbox-exporter`.
That leaves the app running. To also delete the metrics history, run `docker volume rm
boc-hackathon_prometheus-data boc-hackathon_grafana-data boc-hackathon_alertmanager-data` (the
prefix is your compose project name). Don't run `down -v` with these flags unless you also want to
delete the app's database volume (`pgdata`).

### What runs

| Service | Image | Job |
| --- | --- | --- |
| prometheus | `prom/prometheus:v3.16.0` | Scrapes every 15 s, keeps 7 days, evaluates the alert rules |
| alertmanager | `prom/alertmanager:v0.35.1` | Groups alerts and sends them to the receivers |
| alert-logger | `python:3.12.16-slim` | The default receiver: prints each alert as one JSON line |
| grafana | `grafana/grafana:13.3.2` | The "Pyxis" dashboard, provisioned from files |
| postgres-exporter | `prometheuscommunity/postgres-exporter:v0.21.1` | Database up and connections |
| blackbox-exporter | `prom/blackbox-exporter:v0.29.1` | Checks from outside that `web:3000/` and `api:8000/health` answer |

Files: `deploy/monitoring/` (`compose.yml`, `prometheus/prometheus.yml` and `alerts.yml`,
`alertmanager/`, `grafana/`, `blackbox/`, `alert-logger/`). The metrics are defined in
`api/app/metrics.py`.

## The dashboard, panel by panel

**Is everything up?**
- **API / API /health probe / Web app probe / Database**: green UP or red DOWN. "API" means
  Prometheus can read the API's metrics. The probes load the page the way a browser would.
- **DB connections**: how many connections are open to the app database.
- **Requests in flight**: requests the API is working on right now. It should stay close to 0.
  If it keeps climbing, something is stuck (often a slow bank call).

**API traffic**
- **Request rate by route**: requests per second for each API route, top 10. Routes are shown as
  templates (`/proposals/{proposal_id}/approve`), never with real ids.
- **Error rate**: the share of requests that failed. 5xx means a bug or a service that is down.
  4xx means the request was refused, for example "no bank connected yet". Some 4xx is normal.
- **Latency p50 / p95**: half of the requests are faster than p50, and 95% are faster than p95.
- **Slowest routes p95**: the five slowest routes.

**Integrations (BoC, Jinius, JCC)**
- **Calls by provider and mode**: calls per second to each provider. `mock` means demo fixtures
  (MOCK_MODE). `live` means real calls to the sandbox or the integration environment.
- **Failed calls by provider**: calls that ended in `error` or `timeout`.
- **Call latency p95 by provider**: how long the slow calls take.
- **Token requests**: OAuth sign-ins to BoC and Jinius. Any `error` means the client id or
  secret is wrong, or the provider is down.
- **Top operations**: which calls are made most (`list_transactions`, `submit_bulk_payment`, ...).

**Business**
- **Payments sent by kind and outcome**: supplier batches (`mass_payment`), `payroll`, `bill`,
  `standing_order` and `city_fee`. `ok` means the bank accepted it. `rejected` means the bank
  refused it. `error` or `timeout` means it failed on the way. Anything other than `ok` needs a look.
- **Proposals by agent and event**: agent suggestions `created`, `approved`, `dismissed`,
  `executed` and `failed`, for each agent (payments, collections, compliance, financing, ...).
- **Forecast runs and duration**: how often the 90-day forecast is computed and how long one run
  takes. What-ifs and agents run it many times per page, so a high rate is normal.
- **Assistant answers by engine**: answers from the offline `rules` engine and from `claude`.
  "fallback" counts the times Claude failed or was too slow and the rules engine answered.

**Probes and database**: how long each probe takes, connections by state (active, idle, ...),
and commits and rollbacks per second.

## Alerts

The rules are in `deploy/monitoring/prometheus/alerts.yml`. `for:` is how long the problem must
last before the alert fires, so a short blip does not fire it.

| Alert | Fires when | What to do |
| --- | --- | --- |
| PyxisApiDown (critical) | The API's metrics can't be read for 1 min | `docker compose ps` and `docker compose logs api`. The app shows no data |
| PyxisWebDown (critical) | `web:3000` fails its check for 2 min | `docker compose logs web` |
| PyxisDatabaseDown (critical) | Postgres or its exporter is unreachable for 1 min | `docker compose logs db`. Nothing can be saved |
| PyxisHigh5xxRate (warning) | More than 5% of requests fail with 5xx for 5 min (and there is traffic) | Check the API logs for the failing route on the dashboard |
| PyxisSlowApi (warning) | p95 latency is over 2 s for 10 min | Usually a slow bank or Jinius call. Check the integration latency panel |
| BocSandboxErrorRateHigh (warning) | More than 20% of live BoC calls fail for 5 min | The sandbox may be down. For a demo, switch to `MOCK_MODE=true` |
| JiniusErrorRateHigh (warning) | More than 20% of live Jinius calls fail for 5 min | Check the Jinius integration environment and credentials |
| IntegrationTokenFailures (warning) | Any BoC or Jinius token request failed in the last 15 min | Check `BOC_CLIENT_*` / `JINIUS_CLIENT_*` in `.env` |
| PaymentsFailing (critical) | Any payment was rejected, errored or timed out in the last 15 min | Open the Agents page and the audit log. The payment may have reached the bank, so check its status before you retry |

When PyxisApiDown fires, the error-rate and latency alerts are muted, so one outage doesn't send
three alerts.

### Where alerts go

By default, alerts go to the **local logger only**. Nothing leaves your machine:

```bash
docker compose -f docker-compose.yml -f deploy/monitoring/compose.yml logs -f alert-logger
# {"at": "...", "status": "firing", "alert": "PyxisApiDown", "severity": "critical", "summary": "The Pyxis API is not answering", ...}
```

**Add Slack or email.** Put the settings in `.env`, which is never committed. Then restart
Alertmanager with the same `-f` and `--profile` flags: `... up -d alertmanager`.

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
logger keeps receiving every alert. Secrets go into files that only Alertmanager can read
(`api_url_file`, `auth_password_file`). They don't show in the config or on Alertmanager's status
page. For another kind of receiver, add it to `alertmanager.yml` the same way.

To test an alert: stop the API with `docker compose stop api`. After about 1.5 minutes,
PyxisApiDown shows in Prometheus `/alerts`, then in Alertmanager and in the logger. Start the API
again with `docker compose start api`, and the logger prints a `resolved` line.

## The metrics

All of them are in `api/app/metrics.py`. Labels are kept to a small, fixed set: route templates,
provider and operation names, agent names and outcome words. **No ids, amounts, IBANs, names or
other user data go into a label.**

| Metric | Labels |
| --- | --- |
| `pyxis_http_requests_total` | `method`, `route` (template, or `unmatched` for unknown paths), `status` |
| `pyxis_http_request_duration_seconds` (histogram) | `method`, `route` |
| `pyxis_http_requests_in_flight` (gauge) | |
| `pyxis_integration_calls_total` | `provider` (boc, jinius, jcc), `operation` (the client method), `mode` (mock, live), `outcome` (ok, error, timeout) |
| `pyxis_integration_call_duration_seconds` (histogram) | `provider`, `operation`, `mode` |
| `pyxis_integration_token_requests_total` | `provider`, `grant`, `outcome` |
| `pyxis_proposals_total` | `agent`, `event` (created, approved, dismissed, executed, failed) |
| `pyxis_payments_total` | `kind` (mass_payment, payroll, bill, standing_order, city_fee), `outcome` (ok, rejected, error, timeout) |
| `pyxis_forecast_computations_total`, `pyxis_forecast_duration_seconds` | |
| `pyxis_assistant_answers_total` | `engine` (rules, claude) |
| `pyxis_assistant_fallbacks_total` | `reason` (error, timeout) |

Integration calls are counted in the client layer. `BankClient`, `JiniusClient` and `JccGateway`
mix in `MeteredClient`, which times every public `async` method of a concrete client. The mocks
are labelled `mode="mock"`. `BocSandboxClient`, `JiniusApiClient` and `JccTestGateway` are labelled
`mode="live"`. Wrappers that only route calls to other clients (the overlay, composite, imported
and empty clients) are not counted, so each call is counted once.

`/metrics` is handled by the outermost middleware. It is not in `/docs` or the OpenAPI schema, it
gets no CORS headers, and scrapes don't count as API traffic.

## Production

Don't expose `/metrics` publicly. It shows traffic patterns and which integrations are live.

- `deploy/Caddyfile` answers `404` for `/api/metrics`, so the public site never serves it.
- If Prometheus runs next to the API (the same Docker network on the VM), scrape `api:8000/metrics`
  directly.
- If you scrape from somewhere else, set `METRICS_TOKEN` in the API's `.env`. Then `/metrics`
  needs `Authorization: Bearer <token>`. Add `authorization: {credentials: "<token>"}` to the
  `pyxis-api` job in `prometheus.yml`, or use `credentials_file`.
- Set a real `GRAFANA_ADMIN_PASSWORD`, and keep the Grafana, Prometheus and Alertmanager ports on
  `127.0.0.1`. To reach them from your laptop, use an SSH tunnel (`ssh -L 3001:localhost:3001 ...`).
  Don't open them in the firewall.
