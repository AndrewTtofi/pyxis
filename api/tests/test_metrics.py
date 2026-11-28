"""GET /metrics (Prometheus) and the counters behind the dashboard (docs/monitoring.md)."""

import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app import metrics
from app.integrations.bank.mock import MockBankClient
from app.integrations.jinius.api_client import JiniusApiClient
from app.metrics import MetricsMiddleware


def value(name: str, **labels: str) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_metrics_endpoint_serves_prometheus_text(client):
    client.get("/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/plain")
    assert "pyxis_http_requests_total" in res.text
    assert "pyxis_http_request_duration_seconds_bucket" in res.text
    assert "pyxis_http_requests_in_flight" in res.text


def test_metrics_is_hidden_from_docs_and_cors(client):
    assert "/metrics" not in client.get("/openapi.json").json()["paths"]
    res = client.get("/metrics", headers={"Origin": "http://localhost:3000"})
    assert "access-control-allow-origin" not in res.headers
    assert client.post("/metrics").status_code == 405


def test_http_requests_use_the_route_template_not_the_raw_path(client):
    route = "/proposals/{proposal_id}/approve"
    before = value("pyxis_http_requests_total", method="POST", route=route, status="409")
    assert client.post("/proposals/987654/approve").status_code == 409  # no bank connected
    after = value("pyxis_http_requests_total", method="POST", route=route, status="409")
    assert after == before + 1
    client.get("/no/such/path/12345")
    text = client.get("/metrics").text
    assert "987654" not in text and "12345" not in text
    assert 'route="unmatched"' in text
    assert 'route="/metrics"' not in text  # scrapes don't count as traffic


def test_proposals_payments_and_mock_integration_calls_are_counted(client):
    connect(client)
    created = value("pyxis_proposals_total", agent="payments", event="created")
    approved = value("pyxis_proposals_total", agent="payments", event="approved")
    paid = value("pyxis_payments_total", kind="mass_payment", outcome="ok")
    bulk = value(
        "pyxis_integration_calls_total",
        provider="boc",
        operation="submit_bulk_payment",
        mode="mock",
        outcome="ok",
    )
    forecasts = value("pyxis_forecast_computations_total")

    proposals = client.post("/agents/run").json()
    batch = next(p for p in proposals if p["kind"] == "payments.batch")
    assert client.post(f"/proposals/{batch['id']}/approve").json()["status"] == "executed"

    assert value("pyxis_proposals_total", agent="payments", event="created") > created
    assert value("pyxis_proposals_total", agent="payments", event="approved") == approved + 1
    assert value("pyxis_payments_total", kind="mass_payment", outcome="ok") == paid + 1
    assert (
        value(
            "pyxis_integration_calls_total",
            provider="boc",
            operation="submit_bulk_payment",
            mode="mock",
            outcome="ok",
        )
        == bulk + 1
    )
    assert value("pyxis_forecast_computations_total") > forecasts


def test_dismissing_a_proposal_is_counted(client):
    connect(client)
    p = client.post("/agents/run").json()[0]
    before = value("pyxis_proposals_total", agent=p["agent"], event="dismissed")
    client.post(f"/proposals/{p['id']}/reject")
    assert value("pyxis_proposals_total", agent=p["agent"], event="dismissed") == before + 1


def test_a_nested_call_counts_once_and_wrappers_keep_isinstance():
    bank = MockBankClient()
    assert isinstance(bank, MockBankClient)
    labels = {"provider": "boc", "mode": "mock", "outcome": "ok"}
    before = value("pyxis_integration_calls_total", operation="list_accounts", **labels)

    async def outer():
        return await bank.list_accounts("sub")

    asyncio.run(outer())
    assert value("pyxis_integration_calls_total", operation="list_accounts", **labels) == before + 1


def test_live_jinius_errors_timeouts_and_token_failures():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return httpx.Response(401, json={"StatusCode": "Unauthorized", "Detail": "bad"})
        return httpx.Response(200, json={})

    client = JiniusApiClient(
        "https://jinius.test", "id", "secret", transport=httpx.MockTransport(handler)
    )
    tokens = value("pyxis_integration_token_requests_total", provider="jinius",
                   grant="client_credentials", outcome="error")  # fmt: skip
    errors = value("pyxis_integration_calls_total", provider="jinius", operation="list_bills",
                   mode="live", outcome="error")  # fmt: skip
    with pytest.raises(Exception):  # noqa: B017 - JiniusApiError, any failure counts
        asyncio.run(client.list_bills())
    assert value("pyxis_integration_token_requests_total", provider="jinius",
                 grant="client_credentials", outcome="error") > tokens  # fmt: skip
    assert value("pyxis_integration_calls_total", provider="jinius", operation="list_bills",
                 mode="live", outcome="error") == errors + 1  # fmt: skip

    assert metrics.outcome_of(httpx.ReadTimeout("slow")) == "timeout"
    assert metrics.outcome_of(TimeoutError()) == "timeout"
    assert metrics.outcome_of(ValueError("x")) == "error"


def test_metrics_token_requires_bearer():
    from fastapi import FastAPI

    app = FastAPI()
    app.add_middleware(MetricsMiddleware, token="s3cret")
    c = TestClient(app)
    assert c.get("/metrics").status_code == 401
    assert c.get("/metrics", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert c.get("/metrics", headers={"Authorization": "Bearer s3cret"}).status_code == 200
