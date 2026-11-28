"""One-shot setup for the local logging stack (docs/logging.md). Safe to run again.

1. Sets the pyxis-logs ILM policy in Elasticsearch: roll over daily, delete after LOG_RETENTION.
2. Waits for Kibana, then imports (overwriting, by fixed id) the "Pyxis logs" data view and the
   saved searches below, and makes the data view Kibana's default.

Standard library only, so it runs in the plain python image.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

ES = os.environ.get("ELASTICSEARCH_URL", "http://elasticsearch:9200").rstrip("/")
KIBANA = os.environ.get("KIBANA_URL", "http://kibana:5601").rstrip("/")
RETENTION = os.environ.get("LOG_RETENTION", "").strip() or "7d"
DATA_VIEW = "pyxis-logs"

ACCESS_COLUMNS = ["pyxis.method", "pyxis.route", "pyxis.status", "pyxis.duration_ms",
                  "pyxis.request_id"]  # fmt: skip
CALL_COLUMNS = ["pyxis.provider", "pyxis.operation", "pyxis.mode", "pyxis.outcome",
                "pyxis.duration_ms", "pyxis.request_id"]  # fmt: skip

# (id, title, description, KQL, columns)
SEARCHES = [
    ("pyxis-errors", "Errors and warnings",
     "Every container: errors and warnings (API levels; a best guess for web and db text).",
     "log.level : (error or critical or warning)",
     ["service.name", "log.level", "message"]),
    ("pyxis-api-requests", "API requests",
     "One line per API request: route template, status, time, request id.",
     'pyxis.logger : "pyxis.access"', ACCESS_COLUMNS),
    ("pyxis-slow-requests", "API requests slower than 1 s",
     "Usually a slow bank or Jinius call; open one and follow its request id.",
     'pyxis.logger : "pyxis.access" and pyxis.duration_ms > 1000', ACCESS_COLUMNS),
    ("pyxis-integration-calls", "Bank of Cyprus / Jinius / JCC calls",
     "Each integration call (mock or live) and each OAuth token request, with its outcome.",
     'pyxis.event : ("integration_call" or "token_request")', CALL_COLUMNS),
    ("pyxis-integration-failures", "Integration failures",
     "Integration calls and token requests that ended in error or timeout.",
     'pyxis.event : ("integration_call" or "token_request") and not pyxis.outcome : "ok"',
     CALL_COLUMNS),
    ("pyxis-assistant-fallbacks", "Assistant: model fallbacks",
     "The language model failed or took too long, so the rules engine answered.",
     'pyxis.event : "assistant_fallback"',
     ["pyxis.reason", "pyxis.error_type", "pyxis.request_id"]),
    ("pyxis-assistant", "Assistant answers",
     "Which engine answered, the intent and how long it took (never the question text).",
     'pyxis.event : ("assistant_answer" or "assistant_fallback")',
     ["pyxis.engine", "pyxis.intent", "pyxis.outcome", "pyxis.duration_ms", "pyxis.request_id"]),
    ("pyxis-payments", "Payments",
     "Payments sent to the bank by kind and outcome, and agent proposals (never amounts).",
     'pyxis.event : ("payment" or "proposal")',
     ["pyxis.event", "pyxis.kind", "pyxis.agent", "pyxis.outcome", "pyxis.request_id"]),
]


def call(method: str, url: str, body: bytes | None = None, headers: dict | None = None,
         timeout: float = 15) -> tuple[int, str]:  # fmt: skip
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, res.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def wait_for(name: str, url: str, ok, tries: int = 120) -> None:
    for i in range(tries):
        try:
            status, text = call("GET", url, timeout=5)
            if ok(status, text):
                print(f"{name} is up")
                return
        except OSError:
            pass
        if i % 6 == 0:
            print(f"waiting for {name} ...")
        time.sleep(5)
    sys.exit(f"{name} did not come up at {url}")


def ilm_policy() -> None:
    policy = {"policy": {"phases": {
        "hot": {"actions": {"rollover": {"max_age": "1d", "max_primary_shard_size": "1gb"}}},
        "delete": {"min_age": RETENTION, "actions": {"delete": {}}},
    }}}  # fmt: skip
    status, text = call("PUT", f"{ES}/_ilm/policy/pyxis-logs", json.dumps(policy).encode(),
                        {"Content-Type": "application/json"})  # fmt: skip
    if status >= 300:
        sys.exit(f"ILM policy failed: {status} {text}")
    print(f"ILM policy pyxis-logs: delete after {RETENTION}")


def saved_objects() -> str:
    lines = [{
        "type": "index-pattern",
        "id": DATA_VIEW,
        "attributes": {"title": "pyxis-logs-*", "name": "Pyxis logs", "timeFieldName": "@timestamp"},
    }]  # fmt: skip
    for sid, title, description, kql, columns in SEARCHES:
        source = {
            "query": {"query": kql, "language": "kuery"},
            "filter": [],
            "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
        }
        lines.append({
            "type": "search",
            "id": sid,
            "attributes": {
                "title": f"Pyxis · {title}",
                "description": description,
                "columns": columns,
                "sort": [["@timestamp", "desc"]],
                "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps(source)},
            },
            "references": [{
                "name": "kibanaSavedObjectMeta.searchSourceJSON.index",
                "type": "index-pattern",
                "id": DATA_VIEW,
            }],
        })  # fmt: skip
    return "\n".join(json.dumps(line) for line in lines) + "\n"


def kibana_import() -> None:
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="pyxis.ndjson"\r\n'
        "Content-Type: application/ndjson\r\n\r\n"
        f"{saved_objects()}\r\n--{boundary}--\r\n"
    ).encode()
    headers = {"kbn-xsrf": "pyxis-setup",
               "Content-Type": f"multipart/form-data; boundary={boundary}"}  # fmt: skip
    status, text = call("POST", f"{KIBANA}/api/saved_objects/_import?overwrite=true", body, headers)
    result = json.loads(text) if text.startswith("{") else {}
    if status >= 300 or not result.get("success"):
        sys.exit(f"Kibana import failed: {status} {text}")
    print(f"Kibana: imported {result.get('successCount')} objects (data view + saved searches)")

    status, text = call("POST", f"{KIBANA}/api/data_views/default",
                        json.dumps({"data_view_id": DATA_VIEW, "force": True}).encode(),
                        {"kbn-xsrf": "pyxis-setup", "Content-Type": "application/json"})  # fmt: skip
    if status >= 300:
        sys.exit(f"Setting the default data view failed: {status} {text}")
    print("Kibana: 'Pyxis logs' is the default data view")


if __name__ == "__main__":
    wait_for("Elasticsearch", f"{ES}/_cluster/health", lambda s, _: s == 200)
    ilm_policy()
    wait_for("Kibana", f"{KIBANA}/api/status", lambda s, t: s == 200 and '"available"' in t)
    kibana_import()
    print("Done. Open Kibana -> Discover and pick a 'Pyxis ·' saved search.")
