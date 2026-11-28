"""Bank of Cyprus partner API: key auth, partner scoping, the decision flow, audit, webhooks."""

import json

import httpx
import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog
from app.partner import store, webhooks

BOC = {"X-Partner-Key": "dev-boc-partner-key"}
JINIUS = {"X-Partner-Key": "dev-jinius-partner-key"}


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


@pytest.fixture(autouse=True)
def no_auto(monkeypatch):
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", -1)


def submit(client, workspace="personal", amount=250_000):
    connect(client)
    q = client.post(
        "/loans/quote", json={"workspace": workspace, "purpose": "Laptop", "amount_cents": amount}
    ).json()
    r = client.post(
        "/loans/applications",
        json={
            "workspace": workspace,
            "quote_id": q["id"],
            "option_id": q["recommended_option_id"],
            "consent": True,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def decision(**kw):
    body = {
        "decision": "preapproved",
        "amount_cents": 240_000,
        "term_months": 24,
        "apr": 0.075,
        "conditions": [],
        "expires_at": "2026-12-27",
        "reason": "Regular salary",
    }
    return body | kw


@pytest.mark.parametrize("headers", [{}, {"X-Partner-Key": "nope"}])
def test_missing_or_wrong_key_is_401(client, headers):
    r = client.get("/partner/v1/boc/applications", headers=headers)
    assert r.status_code == 401
    assert (
        client.post(
            "/partner/v1/boc/applications/1/decision", json=decision(), headers=headers
        ).status_code
        == 401
    )


def test_other_partners_key_is_403(client):
    assert client.get("/partner/v1/boc/applications", headers=JINIUS).status_code == 403
    assert client.get("/partner/v1/boc/applications/1/pack.pdf", headers=JINIUS).status_code == 403


def test_each_partner_sees_only_its_own_queue(client):
    app = submit(client)
    with SessionLocal() as db:
        other = store.create_item(db, partner="jinius", kind="loan_application", data={})
        db.commit()
        other_id = other.id
    listed = client.get("/partner/v1/boc/applications", headers=BOC).json()["applications"]
    assert [a["id"] for a in listed] == [app["id"]]
    assert client.get(f"/partner/v1/boc/applications/{other_id}", headers=BOC).status_code == 404


def test_full_application_has_only_consented_data(client):
    app = submit(client)
    full = client.get(f"/partner/v1/boc/applications/{app['id']}", headers=BOC).json()
    assert full["consent"]["given"] is True and full["consent"]["shared"]
    assert full["customer"]["name"] == "Maria Georgiou"
    assert set(full["customer"]) <= {
        "type",
        "name",
        "income_monthly_cents",
        "essentials_monthly_cents",
        "existing_monthly_cents",
    }
    assert full["risk"]["grade"] == app["risk_grade"]
    assert full["projection"]["months"]
    assert full["pack_url"].endswith("/pack.pdf")
    r = client.get(full["pack_url"], headers=BOC)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


def test_decision_flow(client, monkeypatch):
    app = submit(client)
    full = client.get(f"/partner/v1/boc/applications/{app['id']}", headers=BOC).json()
    assert full["status"] == "in_review"
    # An officer opened it: the demo auto-decision stands back even when due.
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", 0)
    assert client.get(f"/loans/applications/{app['id']}").json()["status"] == "in_review"

    bad = client.post(
        f"/partner/v1/boc/applications/{app['id']}/decision",
        json=decision(amount_cents=0),
        headers=BOC,
    )
    assert bad.status_code == 422
    body = decision(decision="conditional", conditions=["Latest payslips"])
    r = client.post(f"/partner/v1/boc/applications/{app['id']}/decision", json=body, headers=BOC)
    assert r.status_code == 200, r.text
    seen = client.get(f"/loans/applications/{app['id']}").json()
    assert seen["status"] == "decided" and seen["can_accept"]
    assert seen["decision"]["amount_cents"] == body["amount_cents"]
    assert seen["decision"]["conditions"] == body["conditions"]
    assert seen["decision"]["by"] == "partner:boc" and seen["decision"]["auto"] is False
    again = client.post(
        f"/partner/v1/boc/applications/{app['id']}/decision", json=decision(), headers=BOC
    )
    assert again.status_code == 409
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.actor == "partner:boc")).all()
    actions = [a.action for a in rows]
    assert "partner.request" in actions and "partner.item.decided" in actions
    assert "partner.item.in_review" in actions


def test_declined_cannot_be_accepted(client):
    app = submit(client)
    client.post(
        f"/partner/v1/boc/applications/{app['id']}/decision",
        json=decision(decision="declined", reason="No"),
        headers=BOC,
    )
    seen = client.get(f"/loans/applications/{app['id']}").json()
    assert seen["decision"]["decision"] == "declined" and not seen["can_accept"]
    assert client.post(f"/loans/applications/{app['id']}/accept").status_code == 409


def test_status_filter(client):
    app = submit(client)
    url = "/partner/v1/boc/applications?status="
    assert [a["id"] for a in client.get(url + "submitted", headers=BOC).json()["applications"]] == [
        app["id"]
    ]
    assert client.get(url + "decided", headers=BOC).json()["applications"] == []


def test_webhook_signature(client, monkeypatch):
    body = webhooks.encode("application.submitted", {"id": 1})
    sig = webhooks.sign(body, "dev-boc-partner-key")
    assert sig.startswith("sha256=") and webhooks.verify(body, "dev-boc-partner-key", sig)
    assert not webhooks.verify(body, "other", sig)

    sent: list[dict] = []

    def fake_post(url, content, headers, timeout, **kwargs):
        sent.append({"url": url, "content": content, "headers": headers})
        return httpx.Response(200)

    monkeypatch.setattr(get_settings(), "partner_boc_webhook_url", "https://bank.example/hook")
    monkeypatch.setattr(webhooks.httpx, "post", fake_post)
    app = submit(client)
    assert len(sent) == 1
    hit = sent[0]
    assert hit["headers"][webhooks.EVENT_HEADER] == "application.submitted"
    assert webhooks.verify(
        hit["content"], "dev-boc-partner-key", hit["headers"][webhooks.SIGNATURE_HEADER]
    )
    payload = json.loads(hit["content"])
    assert payload["data"]["id"] == app["id"] and payload["data"]["risk_grade"] == app["risk_grade"]
    with SessionLocal() as db:
        assert db.scalars(select(AuditLog).where(AuditLog.action == "partner.webhook")).first()


def test_partner_api_is_tagged_in_openapi(client):
    spec = client.get("/openapi.json").json()
    tags = {
        t
        for p, ops in spec["paths"].items()
        if p.startswith("/partner/v1/boc")
        for op in ops.values()
        for t in op.get("tags", [])
    }
    assert tags == {"Partner API"}
