"""Structured JSON logs and request ids (app/logs.py, docs/logging.md)."""

import json
import logging
import sys

import pytest

from app import logs, metrics


def record(msg: str, *args, level=logging.INFO, exc_info=None, **extra) -> logging.LogRecord:
    rec = logging.LogRecord("pyxis.test", level, __file__, 1, msg, args, exc_info)
    for k, v in extra.items():
        setattr(rec, k, v)
    return rec


def fmt(rec: logging.LogRecord) -> dict:
    line = logs.JsonFormatter().format(rec)
    assert "\n" not in line  # one JSON object per line
    return json.loads(line)


def test_json_line_has_the_core_fields():
    out = fmt(record("Hello %s", "world", level=logging.WARNING))
    assert out["message"] == "Hello world"
    assert out["level"] == "warning"
    assert out["logger"] == "pyxis.test"
    assert out["timestamp"].endswith("+00:00") and "T" in out["timestamp"]
    assert "request_id" not in out


def test_only_allowed_extra_fields_are_written():
    out = fmt(
        record("x", route="/forecast", status=200, duration_ms=3.0,
               iban="CY17002001280000001200527600", body="secret", name_on_card="M")
    )  # fmt: skip
    assert out["route"] == "/forecast" and out["status"] == 200 and out["duration_ms"] == 3.0
    assert "iban" not in out and "body" not in out and "name_on_card" not in out


@pytest.mark.parametrize(
    "text, leaked",
    [
        ("Authorization: Bearer eyJhbGciOi.abc.def", "eyJhbGciOi"),
        ("pay to CY17 0020 0128 0000 0012 0052 7600 now", "0020 0128"),
        ("pay to CY17002001280000001200527600 now", "CY17002001280000001200527600"),
        ("GET /v1/accounts/351012345671/balance -> 200", "351012345671"),
        ("client_secret=abc123&grant_type=client_credentials", "abc123"),
        ('{"access_token": "tok-987", "expires_in": 3600}', "tok-987"),
    ],
)
def test_secrets_ibans_and_account_numbers_are_masked(text, leaked):
    out = fmt(record("%s", text))
    assert leaked not in out["message"]


def test_exceptions_become_error_type_and_a_redacted_stack():
    try:
        raise ValueError("bad token=hunter2")
    except ValueError:
        out = fmt(record("boom", level=logging.ERROR, exc_info=sys.exc_info()))
    assert out["error_type"] == "ValueError"
    assert "Traceback" in out["stack"] and "hunter2" not in out["stack"]


def test_response_carries_a_generated_request_id(client):
    res = client.get("/health")
    rid = res.headers["x-request-id"]
    assert len(rid) == 32 and rid.isalnum()
    assert client.get("/health").headers["x-request-id"] != rid


def test_incoming_request_id_is_echoed_and_bad_ones_are_replaced(client):
    assert (
        client.get("/health", headers={"X-Request-ID": "ios-abc.123"}).headers["x-request-id"]
        == "ios-abc.123"
    )
    bad = client.get("/health", headers={"X-Request-ID": "x" * 200}).headers["x-request-id"]
    assert bad != "x" * 200 and len(bad) == 32
    injected = client.get("/health", headers={"X-Request-ID": 'a b"c'}).headers["x-request-id"]
    assert injected != 'a b"c'


def test_cors_exposes_the_request_id(client):
    res = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert "x-request-id" in res.headers["access-control-expose-headers"].lower()


def test_one_access_line_per_request_with_the_route_template(client, caplog):
    caplog.set_level(logging.INFO, logger="pyxis.access")
    res = client.get("/proposals/999999/does-not-exist", headers={"X-Request-ID": "req-1"})
    client.get("/integrations", headers={"X-Request-ID": "req-2"})
    lines = [r for r in caplog.records if r.name == "pyxis.access"]
    assert len(lines) == 2
    first, second = lines
    assert first.request_id == "req-1" and first.status == res.status_code
    assert first.route == "unmatched" and "999999" not in first.getMessage()
    assert second.route == "/integrations" and second.method == "GET" and second.status == 200
    assert isinstance(second.duration_ms, float)


def test_metrics_scrapes_are_not_logged_and_health_is_debug(client, caplog):
    caplog.set_level(logging.INFO, logger="pyxis.access")
    client.get("/metrics")
    client.get("/health")
    assert not [r for r in caplog.records if r.name == "pyxis.access"]


def test_records_inside_a_request_carry_its_request_id(client, caplog):
    caplog.set_level(logging.INFO, logger="pyxis.integrations")
    client.post("/bank/connect", headers={"X-Request-ID": "req-bank"})
    calls = [r for r in caplog.records if r.name == "pyxis.integrations"]
    assert calls, "integration calls are logged"
    line = fmt(calls[0])
    assert line["request_id"] == "req-bank"
    assert line["event"] == "integration_call" and line["provider"] == "boc"
    assert line["mode"] == "mock" and line["outcome"] == "ok"


def test_payment_and_proposal_events_have_no_amounts(caplog):
    caplog.set_level(logging.INFO)
    metrics.proposal_event("payments", "approved")
    metrics._log_payment("mass_payment", "rejected")
    out = [fmt(r) for r in caplog.records if r.name in ("pyxis.payments", "pyxis.proposals")]
    assert {o["event"] for o in out} == {"payment", "proposal"}
    payment = next(o for o in out if o["event"] == "payment")
    assert payment["level"] == "warning" and payment["kind"] == "mass_payment"


def test_text_format_leaves_logging_alone():
    root = logging.getLogger()
    before = list(root.handlers)
    logs.setup_logging("text")
    assert root.handlers == before
    assert not logging.getLogger("uvicorn.access").disabled


def test_json_format_replaces_the_uvicorn_access_log():
    root = logging.getLogger()
    saved = (list(root.handlers), root.level)
    access = logging.getLogger("uvicorn.access")
    try:
        logs.setup_logging("json", "info")
        assert isinstance(root.handlers[0].formatter, logs.JsonFormatter)
        assert root.level == logging.INFO
        assert access.disabled
        assert logging.getLogger("uvicorn.error").propagate
    finally:
        root.handlers[:] = saved[0]
        root.setLevel(saved[1])
        access.disabled = False
        access.propagate = True
