# Logs: Elasticsearch, Kibana and Filebeat

Metrics ([monitoring.md](monitoring.md)) tell you *that* something went wrong: the error rate
is up, or the BoC calls are slow. Logs tell you *what* happened on one request. This guide covers
the local log stack that starts with `docker compose up`:

- **Filebeat** reads the logs of every container in the compose project;
- **Elasticsearch** stores them for 7 days;
- **Kibana** lets you search them, with ready-made saved searches.

The API writes **one JSON object per line**, so every field (request id, route, status, time,
provider, outcome, ...) can be searched on its own.

> **Local only.** Elasticsearch runs with security off, so every port is bound to `127.0.0.1`.
> Don't copy this setup to a server as it is (see [Production](#production)).

## Start and stop

Everything starts with the app, from the repo root:

```bash
docker compose up -d --build              # app + monitoring + logging
docker compose up -d --build db api web   # only the app (no monitoring, no logging)
```

Elasticsearch and Kibana take about a minute to come up the first time. The one-shot
`logging-setup` container waits for them, creates the data view and the saved searches, then exits
with code 0 (`docker compose logs logging-setup`).

| What | URL |
| --- | --- |
| Kibana → Discover (the "Pyxis logs" data view) | http://localhost:5601/app/discover |
| Kibana → the saved searches | Discover → **Open** → "Pyxis · ..." |
| Elasticsearch (REST, no sign-in) | http://localhost:9200 |
| The same logs in Grafana | http://localhost:3001/explore → data source "Pyxis logs" |

**Turn the logging stack off** (it uses about 2.7 GB of memory):

```bash
# For now: stop it and keep the app and monitoring running
docker compose stop filebeat kibana elasticsearch

# For good: leave it out of `docker compose up` (put PYXIS_LOGGING=off in .env to keep it off)
PYXIS_LOGGING=off docker compose up -d --remove-orphans
```

`PYXIS_LOGGING=off` makes the root `docker-compose.yml` include `deploy/logging/compose.off.yml`
(empty) instead of `compose.on.yml`. `--remove-orphans` removes the logging containers that are
already running. The API keeps writing JSON lines, which you can still read with
`docker compose logs api`.

**Delete the stored logs:** `docker volume rm boc-hackathon_elasticsearch-data boc-hackathon_filebeat-data`
after stopping the stack. The prefix is your compose project name. Never run `docker compose down -v`
unless you also want to delete the app's database (`pgdata`).

If a port is taken, set `KIBANA_PORT` or `ELASTICSEARCH_PORT` in `.env`.

## How it fits together

```mermaid
flowchart LR
  subgraph app [Pyxis containers]
    api[api<br/>JSON lines]
    web[web]
    db[(db)]
    mon[prometheus, grafana, ...]
  end
  files[/Docker json-file logs<br/>/var/lib/docker/containers/]
  api & web & db & mon --> files
  fb[Filebeat<br/>autodiscover + hints] -- reads --> files
  sock[(docker.sock, read-only)] -- names, labels --> fb
  fb -- decode JSON, add service.name --> es[(Elasticsearch<br/>pyxis-logs-default, 7 days)]
  es --> kib[Kibana :5601<br/>data view + saved searches]
  es --> graf[Grafana :3001<br/>Explore]
  setup[logging-setup<br/>one-shot] -. ILM, data view, searches .-> es & kib
```

| Service | Image | Job |
| --- | --- | --- |
| elasticsearch | `docker.elastic.co/elasticsearch/elasticsearch:9.5.7` | Single node, security off, 1 GB heap (`ELASTICSEARCH_HEAP`), ML off |
| kibana | `docker.elastic.co/kibana/kibana:9.5.7` | Search and Discover, telemetry off, 1 GB Node heap (`KIBANA_HEAP_MB`) |
| filebeat | `docker.elastic.co/beats/filebeat:9.5.7` | Ships this compose project's container logs |
| logging-setup | `python:3.12.16-slim` | One-shot: retention policy, data view, saved searches. Safe to re-run |

Files live in `deploy/logging/`:

- `compose.on.yml` (the stack) and `compose.off.yml` (empty, for `PYXIS_LOGGING=off`)
- `filebeat/filebeat.yml` and `filebeat/ilm-policy.json`
- `setup/setup.py`: the data view, the saved searches and the retention policy

The API side is `api/app/logs.py`.

## What is collected

**Every container of this compose project** (db, api, web, prometheus, alertmanager,
alert-logger, grafana, postgres-exporter, blackbox-exporter) through Docker autodiscover:

- Filebeat asks the Docker socket (mounted read-only) for the running containers and their labels,
  and reads their log files from `/var/lib/docker/containers` (read-only). This works on Docker
  Desktop for Mac too: both paths are inside its Linux VM.
- Containers of other compose projects on the same machine are dropped
  (`docker.container.labels.com_docker_compose_project` must match this project).
- Hints: a container with the label `co.elastic.logs/enabled: "false"` is skipped. Elasticsearch,
  Kibana, Filebeat and logging-setup have it, so the log stack doesn't log itself.
- The services use Docker's `json-file` log driver (10 MB × 3 files per container), set in the
  compose files, because Filebeat can't read the `local` driver that Docker Desktop may default to.

Each document has `@timestamp`, `message`, `log.level`, `service.name` (the compose service),
`container.name`, `container.image.name`, `stream` (stdout or stderr) and `compose.project`.
Lines from the API also have the `pyxis.*` fields below. For the plain-text lines of the other
services, `log.level` is a best guess from the text (`ERROR`, `FATAL`, `WARN`, ...).

## The API's fields

With `LOG_FORMAT=json` (the default in `docker-compose.yml`), the API writes one JSON object per
line and Filebeat puts it under `pyxis.*`:

```json
{"timestamp": "2026-11-28T16:33:24.856+00:00", "level": "info", "logger": "pyxis.access",
 "message": "GET /forecast 200 25.1ms", "request_id": "3f9c...", "event": "http_request",
 "method": "GET", "route": "/forecast", "status": 200, "duration_ms": 25.1}
```

| Field | In Kibana | What |
| --- | --- | --- |
| `timestamp` | `pyxis.timestamp` (`@timestamp` is Docker's time for the same line) | UTC, milliseconds |
| `level` | `log.level` | `debug`, `info`, `warning`, `error`, `critical` |
| `logger` | `pyxis.logger` | `pyxis.access`, `pyxis.integrations`, `pyxis.payments`, `pyxis.proposals`, `pyxis.assistant`, `uvicorn.error`, `app.*` |
| `message` | `message` | Plain words. Masked as described below |
| `request_id` | `pyxis.request_id` | The request this line belongs to: every line written while answering it carries it |
| `event` | `pyxis.event` | `http_request`, `integration_call`, `token_request`, `payment`, `proposal`, `assistant_answer`, `assistant_fallback` |
| `method`, `route`, `status`, `duration_ms` | `pyxis.*` | The access line. `route` is the template (`/proposals/{proposal_id}/approve`), or `unmatched` for an unknown path |
| `provider`, `operation`, `mode`, `outcome` | `pyxis.*` | Integration calls: `boc` / `jinius` / `jcc`, the client method (`list_transactions`, `submit_bulk_payment`, ...), `mock` / `live`, `ok` / `error` / `timeout` |
| `grant` | `pyxis.grant` | OAuth token requests (`client_credentials`, `authorization_code`, ...) |
| `kind`, `agent` | `pyxis.*` | Payments (`mass_payment`, `payroll`, `bill`, ...) and proposals (the agent, with `outcome` = `created`, `approved`, `executed`, `failed`, `dismissed`) |
| `engine`, `intent`, `workspace`, `lang`, `reason` | `pyxis.*` | The assistant: `rules` / `llm` (fallback lines also carry `provider` and `model`), the intent label, `business` / `personal`, `en` / `el`, why the model fell back (`error`, `timeout`) |
| `error_type`, `stack` | `pyxis.*` | The exception class and the (masked) traceback |

**The request id.** Every response has an `X-Request-ID` header. The API keeps a well-formed one
it receives (letters, digits, `.`, `_`, `:`, `-`, at most 128 characters), for example from a proxy
or the iOS app, and makes one otherwise. CORS exposes it, so the web app can read it too.

**One access line per request.** In JSON mode, uvicorn's own access log is switched off and
replaced by the `pyxis.access` line, which has the route template and the request id. `GET /metrics`
is never logged, and `GET /health` (polled by probes) is logged at `debug` only. A 5xx is logged at
`error`, anything else at `info`.

**What is never logged:** tokens, client secrets, passwords, IBANs, account numbers, names,
amounts, request or response bodies, and the assistant's question text. Only a fixed list of
fields can go into a JSON line (`FIELDS` in `api/app/logs.py`), and every message and stack trace
is also masked: `Bearer ...`, `access_token=...`, IBANs and runs of 9 or more digits become
`[redacted]`, `[iban]` and `[number]`. Payment details stay in the audit log
([monitoring.md](monitoring.md#audit-trail-business-observability)).

**Outside compose** (`uvicorn --reload`, pytest), `LOG_FORMAT` defaults to `text` and nothing
changes: uvicorn's plain output, as before. Set `LOG_FORMAT=json` to try the JSON lines locally,
and `LOG_LEVEL=DEBUG` to include the `/health` access lines.

## Saved searches

Kibana → Discover → **Open**. All of them use the "Pyxis logs" data view (`pyxis-logs-*`).

| Saved search | KQL |
| --- | --- |
| Pyxis · Errors and warnings | `log.level : (error or critical or warning)` |
| Pyxis · API requests | `pyxis.logger : "pyxis.access"` |
| Pyxis · API requests slower than 1 s | `pyxis.logger : "pyxis.access" and pyxis.duration_ms > 1000` |
| Pyxis · Bank of Cyprus / Jinius / JCC calls | `pyxis.event : ("integration_call" or "token_request")` |
| Pyxis · Integration failures | `pyxis.event : ("integration_call" or "token_request") and not pyxis.outcome : "ok"` |
| Pyxis · Assistant: model fallbacks | `pyxis.event : "assistant_fallback"` |
| Pyxis · Assistant answers | `pyxis.event : ("assistant_answer" or "assistant_fallback")` |
| Pyxis · Payments | `pyxis.event : ("payment" or "proposal")` |

They are created by `deploy/logging/setup/setup.py` with fixed ids and overwritten on every run,
so a search you change in Kibana is reset on the next `docker compose up`. Save your own under a
new name. To change one for everybody, edit `SEARCHES` in `setup.py` and run
`docker compose up logging-setup`.

![Kibana Discover with the Pyxis logs](screenshots/logging-kibana.png)

## Example queries

Type these into the Discover search bar (KQL), and set the time picker.

```text
# Errors in the last hour (time picker: Last 1 hour)
log.level : error

# Errors from the API only, with the exception class
service.name : "api" and log.level : (error or critical)

# Slow requests: over 2 s
pyxis.event : "http_request" and pyxis.duration_ms > 2000

# Server errors on one route
pyxis.event : "http_request" and pyxis.status >= 500 and pyxis.route : "/proposals/{proposal_id}/approve"

# BoC failures (live sandbox calls), then click pyxis.operation in the field list for "by operation"
pyxis.provider : "boc" and pyxis.mode : "live" and not pyxis.outcome : "ok"

# Token requests that failed (wrong client id or secret?)
pyxis.event : "token_request" and pyxis.outcome : "error"

# Follow one request: everything the API wrote while answering it
pyxis.request_id : "3f9c0e1a2b4d4e7f9a8b7c6d5e4f3a2b"
```

**Follow one request.** Copy the `X-Request-ID` from the browser's network tab (or from
`curl -i`), or click a `pyxis.request_id` value in Discover and choose **Filter for value**.
Sort by `@timestamp` ascending to read it in order: the integration calls first, then the access
line.

**"By operation"**: in Discover, click `pyxis.operation` in the field list for the top values, or
**Visualize** for a bar chart. The same numbers over time are in Grafana ("Failed calls by
provider"), from the metrics.

**From the command line:**

```bash
curl -s 'localhost:9200/pyxis-logs-*/_search?q=pyxis.request_id:3f9c...&sort=@timestamp:asc' | jq '.hits.hits[]._source.message'
curl -s 'localhost:9200/_cat/indices/.ds-pyxis-logs-*?v'
```

## Retention

- Logs go to the data stream `pyxis-logs-default` (backing indices `.ds-pyxis-logs-default-*`),
  with the index template `pyxis-logs-default` (one shard, no replicas, so the single node stays
  green).
- The ILM policy `pyxis-logs` rolls over daily (or at 1 GB) and deletes an index **7 days** after
  rollover. Change it with `LOG_RETENTION` in `.env` (`3d`, `30d`, ...), then run
  `docker compose up logging-setup`.
- Docker keeps at most 30 MB of raw logs per container (`json-file`, 10 MB × 3).

## Memory

Measured with `docker stats` on the full stack, idle after a demo run (Docker Desktop, Apple
silicon):

| Container | Memory |
| --- | --- |
| elasticsearch (1 GB heap) | 1.58 GiB |
| kibana (1 GB Node heap) | 1.10 GiB |
| filebeat | 55 MiB |
| grafana | 270 MiB |
| api | 97 MiB |
| prometheus, alertmanager, exporters, alert-logger | 130 MiB together |
| web, db | 75 MiB together |
| **Total** | **about 3.4 GiB**, of which the log stack is about 2.7 GiB |

Give Docker Desktop at least **6 GB** (Settings → Resources → Memory). On a smaller machine set
`ELASTICSEARCH_HEAP=512m` and `KIBANA_HEAP_MB=768` in `.env`, or turn the log stack off with
`PYXIS_LOGGING=off`.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Elasticsearch exits with `max virtual memory areas vm.max_map_count [65530] is too low` | On a Linux host: `sudo sysctl -w vm.max_map_count=262144` (add it to `/etc/sysctl.conf` to keep it). Docker Desktop for Mac and Windows already sets it |
| Elasticsearch or Kibana exits with code 137 | Out of memory. Give Docker Desktop more memory, or set `ELASTICSEARCH_HEAP=512m` |
| Kibana says "Kibana server is not ready yet" | It's still starting, or waiting for Elasticsearch. Wait a minute, then `docker compose ps` |
| Discover shows no data view | `logging-setup` hasn't run or failed: `docker compose logs logging-setup`, then `docker compose up logging-setup` |
| No documents (`_cat/indices/.ds-pyxis-logs-*` is empty) | `docker compose logs filebeat`. Check that the containers use the `json-file` driver: `docker inspect -f '{{.HostConfig.LogConfig.Type}}' <container>`. Containers created before this change need `docker compose up -d` to be recreated |
| A container's logs are missing | Its compose project must match (`compose.project`), and it must not have `co.elastic.logs/enabled: "false"` |
| API lines have no `pyxis.*` fields | The API isn't writing JSON: check `LOG_FORMAT` (`docker compose exec api env | grep LOG_`). Lines that don't start with `{` (alembic at startup) stay plain |
| Filebeat: `no matching index template` or `same priority` | An old `pyxis-logs*` index template from another setup. Delete it with `curl -XDELETE localhost:9200/_index_template/<name>` and restart Filebeat |
| Disk fills up | Lower `LOG_RETENTION`, or delete the volumes (see [Start and stop](#start-and-stop)) |

## Production

This stack is for local testing. `deploy/compose.prod.yml` doesn't include it, but the API there
can write the same JSON lines with `LOG_FORMAT=json` in its `.env`. For a server:

- turn Elasticsearch security on (`xpack.security.enabled=true`, passwords, TLS), give Filebeat
  an API key, and keep the ports on `127.0.0.1` behind an SSH tunnel;
- or ship the JSON lines to a managed service (Elastic Cloud, or Azure Log Analytics on Container
  Apps, which already collects stdout).
