"""Regression tests for the security audit fixes (docs/security.md)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import engine


def connect(client):
    res = client.post("/bank/connect").json()
    from urllib.parse import parse_qs, urlparse

    q = parse_qs(urlparse(res["authorize_url"]).query)
    return client.post("/bank/callback", json={"code": "x", "state": q["state"][0]})


def test_cross_site_writes_are_blocked(client):
    evil = {"Origin": "https://evil.example"}
    assert client.post("/demo/reset", headers=evil).status_code == 403
    assert client.post("/bank/connect", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    ok = client.post("/bank/connect", headers={"Origin": "http://localhost:3000"})
    assert ok.status_code == 200
    # Reads are not affected
    assert client.get("/bank/status", headers=evil).status_code == 200


def test_oauth_state_is_required_to_match(client):
    client.post("/bank/connect")
    bad = client.post("/bank/callback", json={"code": "x", "state": "forged"})
    assert bad.status_code == 400
    assert client.get("/bank/status").json()["connected"] is False


def test_oauth_state_happy_path_and_single_use(client):
    res = client.post("/bank/connect").json()
    from urllib.parse import parse_qs, urlparse

    state = parse_qs(urlparse(res["authorize_url"]).query)["state"][0]
    assert client.post("/bank/callback", json={"code": "x", "state": state}).status_code == 200
    # Replaying the same redirect does nothing
    assert client.post("/bank/callback", json={"code": "x", "state": state}).status_code == 400


def test_callback_without_any_pending_consent_is_rejected(client):
    assert client.post("/bank/callback", json={"code": "x"}).status_code == 400


def test_unknown_account_ids_are_rejected(client):
    connect(client)
    assert (
        client.get("/bank/transactions", params={"account_id": "../subscriptions/X"}).status_code
        == 404
    )


def test_audit_log_is_append_only_in_the_database(client):
    connect(client)
    with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
        conn.execute(text("UPDATE audit_log SET summary = 'tampered'"))
    with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
        conn.execute(text("DELETE FROM audit_log"))
    # ...but the demo reset (mock mode only) may clear it
    assert client.post("/demo/reset").status_code == 200


def test_paid_bills_are_never_proposed_again(client):
    connect(client)
    batch = next(p for p in client.post("/agents/run").json() if p["kind"] == "payments.batch")
    client.post(f"/proposals/{batch['id']}/approve")
    again = client.post("/agents/run").json()
    paid = {x["bill_id"] for x in batch["payload"]["payments"]}
    for p in again:
        if p["kind"] == "payments.batch" and p["id"] != batch["id"]:
            assert not paid & {x["bill_id"] for x in p["payload"]["payments"]}


def test_failed_execution_does_not_leak_bank_details(client, monkeypatch):
    from app.agents.payments import PaymentsAgent
    from app.integrations.bank.boc_sandbox import BankApiError

    async def boom(self, ctx, kind, payload):
        raise BankApiError("POST", "https://internal.example/v1/massPayments", 500, "secret body")

    monkeypatch.setattr(PaymentsAgent, "execute", boom)
    connect(client)
    batch = next(p for p in client.post("/agents/run").json() if p["kind"] == "payments.batch")
    result = client.post(f"/proposals/{batch['id']}/approve").json()
    assert result["status"] == "failed"
    assert "internal.example" not in str(result) and "secret body" not in str(result)
    assert "internal.example" not in str(client.get("/audit").json())
    # A failed payment is not re-proposed automatically (it may have reached the bank)
    ids = [p["id"] for p in client.post("/agents/run").json() if p["kind"] == "payments.batch"]
    assert ids == [batch["id"]]


def test_what_ifs_do_not_change_what_the_agents_propose(client):
    """Owner what-ifs are hypothetical: they must not suppress a real reminder or payment move."""
    connect(client)
    before = {p["kind"] for p in client.post("/agents/run").json()}
    client.post("/demo/reset")
    connect(client)
    opts = client.get("/cashflow").json()
    overdue = next(i for i in opts["invoices"] if i["status"] == "overdue")
    client.post(
        "/cashflow/what-ifs",
        json={"kind": "collection", "ref_id": overdue["id"], "on_date": "2026-12-01"},
    )
    client.post(
        "/cashflow/what-ifs",
        json={
            "kind": "one_off",
            "label": "Lottery win",
            "amount_cents": 5_000_000,
            "on_date": "2026-12-01",
        },
    )
    after = {p["kind"] for p in client.post("/agents/run").json()}
    assert before == after


def test_what_ifs_are_capped(client):
    from app.routers.cashflow import MAX_WHAT_IFS  # noqa: PLC0415

    connect(client)
    body = {"kind": "one_off", "label": "x", "amount_cents": -100, "on_date": "2026-12-01"}
    for _ in range(MAX_WHAT_IFS):
        assert client.post("/cashflow/what-ifs", json=body).status_code == 201
    assert client.post("/cashflow/what-ifs", json=body).status_code == 409


def test_export_is_not_a_get(client):
    assert client.get("/profile/export").status_code == 405
