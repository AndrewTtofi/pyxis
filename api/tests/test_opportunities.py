"""Jinius sales opportunities (docs/smart-loans-and-partner-apis.md §2): shown to the owner first,
sent to Jinius only with consent, assessed (mock rules or the portal), and added to the forecast
only when the owner confirms an approved one. Assertions use API-derived values, not fixed euros."""

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog, PartnerItem, PlanAdjustment
from app.opportunities import feed

JINIUS = {"X-Partner-Key": "dev-jinius-partner-key"}


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "partner_jinius_key", "dev-jinius-partner-key")
    monkeypatch.setattr(s, "partner_boc_key", "dev-boc-partner-key")
    monkeypatch.setattr(s, "partner_auto_decision_s", -1.0)  # portal only unless a test says so
    monkeypatch.setattr(s, "partner_jinius_webhook_url", "")


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def audit(action):
    with SessionLocal() as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


def opp(client, opp_id):
    r = client.get(f"/opportunities/{opp_id}")
    assert r.status_code == 200, r.text
    return r.json()


def lowest(client):
    return client.get("/forecast").json()["summary"]["lowest_balance_cents"]


def test_needs_a_bank_connection(client):
    assert client.get("/opportunities").status_code == 409


def test_feed_shows_every_opportunity_open_with_its_numbers(client):
    connect(client)
    d = client.get("/opportunities").json()
    assert {x["id"] for x in d["items"]} == set(feed.ids())
    assert d["open"] == len(feed.ids()) and d["waiting"] == 0
    for x in d["items"]:
        assert x["status"] == "open"
        assert x["margin_cents"] == x["value_cents"] - x["cost_cents"] > 0
        costs = [f for f in x["flows"] if f["kind"] == "cost"]
        receipts = [f for f in x["flows"] if f["kind"] == "receipt"]
        assert sum(f["amount_cents"] for f in receipts) == x["value_cents"]
        assert -sum(f["amount_cents"] for f in costs) == x["cost_cents"]
        # ingredients are paid before the buyer pays
        assert x["cash"]["first_cost_date"] < x["cash"]["first_payment_date"]
        assert x["risk"]["grade"] in "ABCDE" and x["risk"]["factors"]
        assert x["capacity"]["spare_hours_week"] == feed.spare_hours_week()
        assert {s["key"] for s in x["shared"]} >= {"order", "invoice_history", "forecast"}
        if x["financing"]["needed"]:
            assert x["financing"]["amount_cents"] % 10_000 == 0
            assert x["financing"]["quote"]["offer_id"] == x["id"]


def test_some_opportunity_needs_financing_and_another_does_not(client):
    connect(client)
    items = client.get("/opportunities").json()["items"]
    needs = [x for x in items if x["financing"]["needed"]]
    fine = [x for x in items if not x["financing"]["needed"]]
    assert needs and fine
    for x in needs:  # it deepens the low point by about what it asks to finance
        extra = x["cash"]["lowest_without_cents"] - x["cash"]["lowest_with_cents"]
        assert 0 < extra <= x["financing"]["amount_cents"] < extra + 10_000


def test_accept_requires_consent_and_records_only_what_was_listed(client):
    connect(client)
    r = client.post("/opportunities/opp-xmas-catering/accept", json={"consent": False})
    assert r.status_code == 400 and r.json()["detail_el"]
    with SessionLocal() as db:
        assert db.scalar(select(PartnerItem)) is None
    r = client.post("/opportunities/opp-xmas-catering/accept", json={"consent": True})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "submitted" and out["partner_ref"] and out["message_el"]
    with SessionLocal() as db:
        item = db.scalar(select(PartnerItem))
        assert item.partner == "jinius" and item.kind == "opportunity"
        assert set(item.data) == {
            "opportunity_id",
            "review",
            "opportunity",
            "business",
            "verified",
            "forecast",
            "capacity",
            "risk",
            "consent",
        }
        assert item.data["consent"]["shared"] == [s["key"] for s in out["shared"]]
        assert "iban" not in str(item.data).lower()
    [entry] = audit("opportunity.submitted")
    assert entry.actor == "user" and entry.entity_id == "opp-xmas-catering"
    # can't send twice
    assert (
        client.post("/opportunities/opp-xmas-catering/accept", json={"consent": True}).status_code
        == 409
    )


def test_mock_auto_assessment_approves_a_marketplace_order(client, monkeypatch):
    connect(client)
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", 0.0)
    client.post("/opportunities/opp-xmas-catering/accept", json={"consent": True})
    x = opp(client, "opp-xmas-catering")
    assert x["status"] == "approved"
    assert x["assessment"]["by"] == "auto" and x["assessment"]["terms"]["payment_days"] >= 0
    [entry] = audit("jinius.opportunity.assessed")
    assert entry.actor == "partner:jinius"
    # manual-review opportunities are not auto-decided
    client.post("/opportunities/opp-hotel-credit/accept", json={"consent": True})
    assert opp(client, "opp-hotel-credit")["status"] == "submitted"


def test_forecast_unchanged_until_owner_confirms_an_approved_order(client, monkeypatch):
    connect(client)
    before = lowest(client)
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", 0.0)
    client.post("/opportunities/opp-xmas-catering/accept", json={"consent": True})
    x = opp(client, "opp-xmas-catering")
    assert x["status"] == "approved"
    assert lowest(client) == before  # sent and approved: still no change
    with SessionLocal() as db:
        assert db.scalar(select(PlanAdjustment)) is None
    r = client.post("/opportunities/opp-xmas-catering/confirm")
    assert r.status_code == 200, r.text
    won = r.json()
    assert won["status"] == "won"
    with SessionLocal() as db:
        rows = list(db.scalars(select(PlanAdjustment)))
    assert len(rows) == len(won["flows"])
    assert {r.kind for r in rows} == {"opportunity"} and {r.source for r in rows} == {"agent"}
    assert sum(r.amount_cents for r in rows) == won["margin_cents"]
    # approved terms (payment days) are what the forecast uses
    days = x["assessment"]["terms"]["payment_days"]
    receipt = next(f for f in won["flows"] if f["kind"] == "receipt")
    assert receipt["date"] > won["deliveries"][0]["date"] or days == 0
    after = lowest(client)
    assert after == won["won"]["cash"]["lowest_with_cents"] != before
    [entry] = audit("opportunity.confirmed")
    assert entry.details["lowest_after_cents"] == after
    # confirming twice is refused
    assert client.post("/opportunities/opp-xmas-catering/confirm").status_code == 409


def test_cannot_confirm_before_approval(client):
    connect(client)
    assert client.post("/opportunities/opp-hotel-credit/confirm").status_code == 409
    client.post("/opportunities/opp-hotel-credit/accept", json={"consent": True})
    assert client.post("/opportunities/opp-hotel-credit/confirm").status_code == 409


def test_dismiss_is_audited_and_final(client):
    connect(client)
    before = lowest(client)
    r = client.post("/opportunities/opp-canteen-tender/dismiss")
    assert r.status_code == 200 and r.json()["status"] == "dismissed"
    assert audit("opportunity.dismissed")
    assert (
        client.post("/opportunities/opp-canteen-tender/accept", json={"consent": True}).status_code
        == 409
    )
    assert lowest(client) == before


def test_unknown_opportunity_is_404(client):
    connect(client)
    assert client.get("/opportunities/nope").status_code == 404
    assert client.post("/opportunities/nope/accept", json={"consent": True}).status_code == 404


def test_result_comes_back_as_an_alert(client):
    connect(client)
    client.post("/opportunities/opp-hotel-credit/accept", json={"consent": True})
    item_id = client.get("/partner/v1/jinius/opportunities", headers=JINIUS).json()["items"][0][
        "id"
    ]
    r = client.post(
        f"/partner/v1/jinius/opportunities/{item_id}/assessment",
        headers=JINIUS,
        json={
            "decision": "approved",
            "terms": {"payment_days": 30, "credit_limit_cents": 288000},
            "reason": "Repeat buyer with a good record",
        },
    )
    assert r.status_code == 200, r.text
    alerts = client.get("/alerts").json()["alerts"]
    mine = [a for a in alerts if a["kind"] == "opportunity"]
    assert len(mine) == 1 and mine[0]["title_el"] and mine[0]["href"].startswith("/jinius")
    client.post("/opportunities/opp-hotel-credit/confirm")
    assert not [a for a in client.get("/alerts").json()["alerts"] if a["kind"] == "opportunity"]


def test_assistant_lists_new_orders_in_both_languages(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "rules")
    monkeypatch.setattr(s, "anthropic_api_key", "")
    connect(client)
    for text, lang in (("any new orders?", "en"), ("υπάρχουν νέες παραγγελίες;", "el")):
        r = client.post(
            "/assistant/chat",
            json={
                "messages": [{"role": "user", "content": text}],
                "workspace": "business",
                "lang": lang,
            },
        )
        assert r.status_code == 200, r.text
        d = r.json()
        assert "Jinius" in d["reply"], d
        paths = [a.get("path") or a.get("href") for a in d["actions"]]
        assert any(p and "/opportunities/" in p and p.endswith("/accept") for p in paths)
        accept = next(a for a in d["actions"] if (a.get("path") or "").endswith("/accept"))
        assert accept["body"] == {"consent": True} and accept["confirm"] is True
