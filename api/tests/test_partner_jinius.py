"""Partner API for Jinius (/partner/v1/jinius): key auth (401/403), scoped queue, consent-only data,
the assessment flow back to the owner, order status updates, audit as partner:jinius, and no
forecast change before the owner accepts."""

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog, PartnerItem

JINIUS = {"X-Partner-Key": "dev-jinius-partner-key"}
BOC = {"X-Partner-Key": "dev-boc-partner-key"}


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "partner_jinius_key", "dev-jinius-partner-key")
    monkeypatch.setattr(s, "partner_boc_key", "dev-boc-partner-key")
    monkeypatch.setattr(s, "partner_auto_decision_s", -1.0)
    monkeypatch.setattr(s, "partner_jinius_webhook_url", "")


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def send(client, opp_id="opp-hotel-credit"):
    r = client.post(f"/opportunities/{opp_id}/accept", json={"consent": True})
    assert r.status_code == 200, r.text
    items = client.get("/partner/v1/jinius/opportunities", headers=JINIUS).json()["items"]
    return next(i for i in items if i["opportunity_id"] == opp_id)


@pytest.mark.parametrize(
    "path",
    [
        "/partner/v1/jinius/opportunities",
        "/partner/v1/jinius/orders",
        "/partner/v1/jinius/opportunities/1",
    ],
)
def test_requires_the_jinius_key(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"X-Partner-Key": "wrong"}).status_code == 401
    assert client.get(path, headers=BOC).status_code == 403


def test_boc_key_cannot_assess(client):
    connect(client)
    item = send(client)
    r = client.post(
        f"/partner/v1/jinius/opportunities/{item['id']}/assessment",
        headers=BOC,
        json={"decision": "approved", "reason": "x"},
    )
    assert r.status_code == 403


def test_jinius_cannot_see_boc_rows(client):
    with SessionLocal() as db:
        db.add(
            PartnerItem(
                partner="boc",
                kind="opportunity",
                ref="BOC-OPP-0001",
                workspace="business",
                status="submitted",
                data={},
                decision={},
            )
        )
        db.commit()
        boc_id = db.scalar(select(PartnerItem.id))
    assert client.get("/partner/v1/jinius/opportunities", headers=JINIUS).json()["items"] == []
    assert (
        client.get(f"/partner/v1/jinius/opportunities/{boc_id}", headers=JINIUS).status_code == 404
    )


def test_queue_is_empty_until_the_owner_consents(client):
    connect(client)
    client.get("/opportunities")
    assert client.get("/partner/v1/jinius/opportunities", headers=JINIUS).json()["count"] == 0


def test_detail_has_the_verified_summary_and_nothing_more(client):
    connect(client)
    item = send(client)
    r = client.get(f"/partner/v1/jinius/opportunities/{item['id']}", headers=JINIUS)
    assert r.status_code == 200, r.text
    d = r.json()
    sub = d["submission"]
    assert d["status"] == "in_review"  # opened in the portal
    assert sub["business"]["name"] and sub["opportunity"]["buyer"]["name"]
    inv = sub["verified"]["invoice_history"]
    assert inv["invoices"] > 0 and inv["invoiced_cents"] > 0
    assert sub["forecast"]["snippet"] and sub["risk"]["grade"] in "ABCDE"
    assert "auto_terms" not in sub["opportunity"]
    text = str(sub).lower()
    for secret in ("iban", "account_id", "transaction", "subscription"):
        assert secret not in text


def test_assessment_flow_back_to_the_owner_without_moving_the_forecast(client):
    connect(client)
    before = client.get("/forecast").json()["summary"]["lowest_balance_cents"]
    item = send(client)
    r = client.post(
        f"/partner/v1/jinius/opportunities/{item['id']}/assessment",
        headers=JINIUS,
        json={"decision": "needs_info", "reason": "Send last quarter's delivery notes"},
    )
    assert r.status_code == 200 and r.json()["status"] == "needs_info"
    owner = client.get("/opportunities/opp-hotel-credit").json()
    assert owner["status"] == "needs_info" and owner["assessment"]["reason"].startswith("Send")
    r = client.post(
        f"/partner/v1/jinius/opportunities/{item['id']}/assessment",
        headers=JINIUS,
        json={"decision": "approved", "terms": {"payment_days": 21}, "reason": "OK"},
    )
    assert r.status_code == 200 and r.json()["assessment"]["terms"] == {"payment_days": 21}
    owner = client.get("/opportunities/opp-hotel-credit").json()
    assert owner["status"] == "approved" and owner["assessment"]["by"] == "portal"
    # approved terms change the payment dates the owner sees
    for d, f in zip(
        owner["deliveries"], [f for f in owner["flows"] if f["kind"] == "receipt"], strict=True
    ):
        assert f["date"] > d["date"]
    assert client.get("/forecast").json()["summary"]["lowest_balance_cents"] == before
    # a decided item can't be decided again
    r = client.post(
        f"/partner/v1/jinius/opportunities/{item['id']}/assessment",
        headers=JINIUS,
        json={"decision": "declined", "reason": "x"},
    )
    assert r.status_code == 409
    # the owner confirms: the portal sees it
    client.post("/opportunities/opp-hotel-credit/confirm")
    assert client.get("/forecast").json()["summary"]["lowest_balance_cents"] != before
    listed = client.get("/partner/v1/jinius/opportunities", headers=JINIUS).json()["items"]
    assert listed[0]["owner_confirmed"] is True


def test_every_partner_call_is_audited(client):
    connect(client)
    item = send(client)
    client.get(f"/partner/v1/jinius/opportunities/{item['id']}", headers=JINIUS)
    client.post(
        f"/partner/v1/jinius/opportunities/{item['id']}/assessment",
        headers=JINIUS,
        json={"decision": "declined", "reason": "Credit limit reached"},
    )
    with SessionLocal() as db:
        rows = list(db.scalars(select(AuditLog).where(AuditLog.actor == "partner:jinius")))
    actions = {r.action for r in rows}
    assert "partner.request" in actions and "jinius.opportunity.assessed" in actions
    assert client.get("/opportunities/opp-hotel-credit").json()["status"] == "declined"


def test_status_filter_and_bad_decision(client):
    connect(client)
    item = send(client)
    q = client.get(
        "/partner/v1/jinius/opportunities", params={"status": "submitted"}, headers=JINIUS
    )
    assert [i["id"] for i in q.json()["items"]] == [item["id"]]
    r = client.post(
        f"/partner/v1/jinius/opportunities/{item['id']}/assessment",
        headers=JINIUS,
        json={"decision": "maybe", "reason": "x"},
    )
    assert r.status_code == 422


def test_orders_flow_and_cancel_refunds_cash(client):
    connect(client)
    accounts = lambda: client.get("/personal/overview").json()["accounts"]  # noqa: E731
    cur = lambda: next(a["balance_cents"] for a in accounts() if a["id"] == "cur")  # noqa: E731
    start = cur()
    listing = client.get("/marketplace/search", params={"q": "coffee machine"}).json()["items"][0]
    order = client.post(
        "/marketplace/orders", json={"listing_id": listing["id"], "pay_with": "cash"}
    ).json()
    listed = client.get("/partner/v1/jinius/orders", headers=JINIUS).json()["items"]
    assert [o["id"] for o in listed] == [order["id"]] and listed[0]["status"] == "placed"
    url = f"/partner/v1/jinius/orders/{order['id']}/status"
    assert client.post(url, headers=JINIUS, json={"status": "delivered"}).status_code == 409
    assert (
        client.post(url, headers=JINIUS, json={"status": "confirmed"}).json()["status"]
        == "confirmed"
    )
    assert client.post(url, headers=BOC, json={"status": "cancelled"}).status_code == 403
    r = client.post(url, headers=JINIUS, json={"status": "cancelled", "note": "Out of stock"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert cur() == start  # refunded
    mine = client.get("/marketplace/orders").json()["items"][0]
    assert mine["status"] == "cancelled" and [h["status"] for h in mine["history"]] == [
        "placed",
        "confirmed",
        "cancelled",
    ]
