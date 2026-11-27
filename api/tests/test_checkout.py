"""Buy now, pay with Bank of Cyprus on Jinius: checkout instalments (3/6/12) from the person's cash
flow, the instant pre-approval in the BoC queue, the order with the merchant paid in full upfront,
the instalments in the upcoming payments, never when unaffordable (D/E), the guided plan and the
assistant (rules and Claude engines). Values come from the API, not hardcoded."""

import sys
import types

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog

BOC = {"X-Partner-Key": "dev-boc-partner-key"}
JINIUS = {"X-Partner-Key": "dev-jinius-partner-key"}


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def listing(client, q="phone"):
    return client.get(f"/marketplace/search?q={q}&workspace=personal").json()["items"][0]


def quote(client, x):
    r = client.post(
        "/loans/quote",
        json={
            "workspace": "personal",
            "purpose": x["title"],
            "amount_cents": x["total_cents"],
            "kind": "checkout",
            "merchant": x["merchant"],
            "offer_id": x["id"],
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_quote_has_three_short_options_and_one_grade_sentence(client):
    connect(client)
    x = listing(client)
    q = quote(client, x)
    assert q["kind"] == "checkout"
    assert [o["term_months"] for o in q["options"]] == [3, 6, 12]
    assert all(o["kind"] == "instalments" and o["amount_cents"] == x["total_cents"]
               for o in q["options"])  # fmt: skip
    co = q["checkout"]
    assert co["available"] is True and co["grade"] in "ABC"
    assert co["sentence_en"].startswith(f"Grade {co['grade']}") and co["sentence_el"]
    assert "paid in full" in co["merchant_paid_en"]
    best = next(o for o in q["options"] if o["id"] == q["recommended_option_id"])
    assert best["risk"]["grade"] not in ("D", "E")


def test_checkout_end_to_end_merchant_paid_and_instalments_upcoming(client):
    connect(client)
    x = listing(client)
    q = quote(client, x)
    r = client.post("/marketplace/checkout", json={"listing_id": x["id"], "quote_id": q["id"],
                                                   "option_id": q["recommended_option_id"],
                                                   "consent": True})  # fmt: skip
    assert r.status_code == 200, r.text
    body = r.json()
    app, order = body["application"], body["order"]
    assert app["status"] == "accepted" and app["kind"] == "checkout"
    assert order["pay_with"] == "instalments" and order["application_id"] == app["ref"]
    mp = order["merchant_payment"]
    assert mp == {**mp, "by": "boc", "status": "paid_in_full", "amount_cents": x["total_cents"]}
    assert mp["label_en"] == "Paid in full by Bank of Cyprus"
    inst = order["instalments"]
    assert inst["count"] == app["decision"]["term_months"]

    # The customer's instalments are in the upcoming payments
    upcoming = client.get("/personal/overview").json()["upcoming"]
    assert any("Bank of Cyprus instalments" in u["label"]
               and u["amount_cents"] == -inst["monthly_cents"] for u in upcoming)  # fmt: skip

    # Both partner queues have it: BoC the application, Jinius the order, paid in full by BoC
    boc = client.get("/partner/v1/boc/applications", headers=BOC).json()
    boc_items = boc if isinstance(boc, list) else boc.get("items", boc.get("applications", []))
    assert any(a["ref"] == app["ref"] for a in boc_items)
    orders = client.get("/partner/v1/jinius/orders", headers=JINIUS).json()["items"]
    o = next(o for o in orders if o["ref"] == order["ref"])
    assert o["merchant_payment"]["label_en"] == "Paid in full by Bank of Cyprus"

    # The guided plan: pre-approval and order done, delivery next
    plan = client.get(f"/plans/{body['plan_id']}").json()
    status = {s["id"]: s["status"] for s in plan["steps"]}
    assert status["preapproval"] == "done" and status["order"] == "done"
    assert status["delivery"] == "ready"

    with SessionLocal() as db:
        acts = [a.action for a in db.scalars(select(AuditLog))]
    for a in ("loans.consent", "marketplace.order.placed", "partner.item.created"):
        assert a in acts


def test_never_when_unaffordable(client):
    connect(client)
    big = 4_900_000
    r = client.post("/loans/quote", json={"workspace": "personal", "purpose": "Car",
                                          "amount_cents": big, "kind": "checkout"})  # fmt: skip
    q = r.json()
    co = q["checkout"]
    assert co["available"] is False and co["grade"] in ("D", "E")
    assert co["alternative_en"] and co["alternative_el"]
    if co.get("max_price_cents"):
        assert co["max_price_cents"] < big
    r = client.post("/loans/applications", json={"workspace": "personal", "quote_id": q["id"],
                                                 "option_id": q["options"][0]["id"],
                                                 "consent": True})  # fmt: skip
    assert r.status_code == 422
    assert client.get("/loans/applications?workspace=personal").json()["applications"] == []


def test_checkout_needs_consent_and_a_matching_quote(client):
    connect(client)
    x = listing(client)
    q = quote(client, x)
    r = client.post(
        "/marketplace/checkout",
        json={
            "listing_id": x["id"],
            "quote_id": q["id"],
            "option_id": "checkout_3",
            "consent": False,
        },
    )
    assert r.status_code == 422
    other = listing(client, "laptop")
    r = client.post(
        "/marketplace/checkout",
        json={
            "listing_id": other["id"],
            "quote_id": q["id"],
            "option_id": "checkout_3",
            "consent": True,
        },
    )
    assert r.status_code == 422


def ask(client, text, lang="en"):
    r = client.post("/assistant/chat", json={"messages": [{"role": "user", "content": text}],
                                             "workspace": "personal", "lang": lang})  # fmt: skip
    assert r.status_code == 200, r.text
    return r.json()


def test_assistant_rules_engine_en_el(client):
    connect(client)
    x = listing(client)
    q = quote(client, x)
    best = next(o for o in q["options"] if o["id"] == q["recommended_option_id"])
    en = ask(client, "Can I pay for a phone in instalments?")
    assert f"{best['term_months']} months" in en["reply"] and "Bank of Cyprus" in en["reply"]
    assert any((a.get("href") or "").startswith("/personal/offers?") for a in en["actions"])
    el = ask(client, "Μπορώ να πάρω κινητό σε δόσεις;", "el")
    assert "δόσεις" in el["reply"]
    # Asking saves nothing
    assert client.get("/loans/applications?workspace=personal").json()["applications"] == []


class _Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_assistant_claude_engine_tool(client, monkeypatch):
    connect(client)
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "claude")
    monkeypatch.setattr(s, "anthropic_api_key", "test-key-not-real")
    log: list[dict] = []

    class Messages:
        async def create(self, **kw):
            log.append(kw)
            if len(log) == 1:
                return _Block(stop_reason="tool_use", content=[_Block(
                    type="tool_use", id="t1", name="checkout_quote",
                    input={"query": "laptop"})])  # fmt: skip
            return _Block(stop_reason="end_turn", content=[_Block(type="text", text="Yes.")])

    fake = types.ModuleType("anthropic")

    class AsyncAnthropic:
        def __init__(self, **kw):
            self.messages = Messages()

    fake.AsyncAnthropic = AsyncAnthropic
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    r = client.post("/assistant/chat", json={"messages": [{"role": "user", "content": "laptop?"}],
                                             "workspace": "personal", "lang": "en"})  # fmt: skip
    body = r.json()
    assert body["engine"] == "claude"
    names = {t["name"] for t in log[0]["tools"]}
    assert "checkout_quote" in names
    result = log[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and '"available": true' in result["content"]
