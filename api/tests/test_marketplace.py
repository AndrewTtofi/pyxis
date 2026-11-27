"""Personal purchases from the Jinius Marketplace (mock listings): search, cash orders that move the
personal balance, loan orders that need a Bank of Cyprus pre-approval, and the assistant."""

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog, PartnerItem
from app.opportunities import marketplace


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "partner_jinius_webhook_url", "")
    monkeypatch.setattr(s, "assistant_engine", "rules")
    monkeypatch.setattr(s, "anthropic_api_key", "")


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def balance(client):
    accounts = client.get("/personal/overview").json()["accounts"]
    return next(a["balance_cents"] for a in accounts if a["id"] == "cur")


@pytest.mark.parametrize("q", ["laptop", "λάπτοπ", "φορητό υπολογιστή", "I want to buy a laptop"])
def test_search_finds_laptops_in_english_and_greek(client, q):
    connect(client)
    r = client.get("/marketplace/search", params={"q": q, "workspace": "personal"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["category"] == "laptop" and d["items"]
    prices = [x["price_cents"] for x in d["items"]]
    assert prices == sorted(prices)
    for x in d["items"]:
        assert x["category"] == "laptop" and x["mock"] is True
        assert x["label"] == f"Sold by {x['merchant']} on Jinius Marketplace (mock)"
        assert x["merchant"] in x["label_el"]
        assert x["total_cents"] == x["price_cents"] + x["delivery_fee_cents"]
        assert x["cash_ok"] == (x["total_cents"] <= d["balance_cents"])


@pytest.mark.parametrize(
    "q,cat",
    [
        ("bike", "bike"),
        ("ποδήλατο", "bike"),
        ("sofa", "sofa"),
        ("πλυντήριο", "washing_machine"),
        ("κινητό", "phone"),
    ],
)
def test_search_categories(client, q, cat):
    connect(client)
    d = client.get("/marketplace/search", params={"q": q}).json()
    assert d["category"] == cat and all(x["category"] == cat for x in d["items"])


def test_search_with_nothing_matching_is_empty(client):
    connect(client)
    assert client.get("/marketplace/search", params={"q": "zzzz"}).json()["items"] == []


def test_cash_order_moves_the_personal_balance_and_is_audited(client):
    connect(client)
    before = balance(client)
    listing = client.get("/marketplace/search", params={"q": "laptop"}).json()["items"][0]
    r = client.post("/marketplace/orders", json={"listing_id": listing["id"], "pay_with": "cash"})
    assert r.status_code == 200, r.text
    o = r.json()
    assert o["status"] == "placed" and o["amount_cents"] == listing["total_cents"]
    assert o["ref"].startswith("JINIUS-") and o["message_el"]
    assert balance(client) == before - listing["total_cents"]
    with SessionLocal() as db:
        [entry] = db.scalars(
            select(AuditLog).where(AuditLog.action == "marketplace.order.placed")
        ).all()
        assert entry.details["balance_after_cents"] == before - listing["total_cents"]
        item = db.scalar(select(PartnerItem).where(PartnerItem.kind == "order"))
        # the merchant gets a first name and a city, nothing else about the customer
        assert set(item.data["buyer"]) == {"name", "city"} and " " not in item.data["buyer"]["name"]
    assert [x["id"] for x in client.get("/marketplace/orders").json()["items"]] == [o["id"]]


def test_cash_order_larger_than_the_balance_is_refused(client, monkeypatch):
    connect(client)
    have = balance(client)
    pricey = dict(marketplace.listings()[0], id="jm-test-pricey", price_cents=have + 100)
    monkeypatch.setattr(marketplace, "listings", lambda: [pricey])
    r = client.post(
        "/marketplace/orders", json={"listing_id": "jm-test-pricey", "pay_with": "cash"}
    )
    assert r.status_code == 409 and r.json()["detail_el"]
    assert balance(client) == have


def test_loan_order_needs_a_preapproved_application(client):
    connect(client)
    listing = client.get("/marketplace/search", params={"q": "e-bike"}).json()["items"][0]
    before = balance(client)
    r = client.post("/marketplace/orders", json={"listing_id": listing["id"], "pay_with": "loan"})
    assert r.status_code == 409
    r = client.post(
        "/marketplace/orders",
        json={"listing_id": listing["id"], "pay_with": "loan", "application_id": "999"},
    )
    assert r.status_code == 409
    # a pre-approved Bank of Cyprus application that covers it
    with SessionLocal() as db:
        app_row = PartnerItem(
            partner="boc",
            kind="loan_application",
            ref="BOC-LOA-0001",
            workspace="personal",
            status="decided",
            data={"amount_cents": listing["total_cents"]},
            decision={"decision": "preapproved", "amount_cents": listing["total_cents"]},
        )
        db.add(app_row)
        db.commit()
    r = client.post(
        "/marketplace/orders",
        json={"listing_id": listing["id"], "pay_with": "loan", "application_id": "BOC-LOA-0001"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["pay_with"] == "loan" and r.json()["application_id"] == "BOC-LOA-0001"
    assert balance(client) == before  # the bank pays the merchant from the loan
    again = client.post(
        "/marketplace/orders",
        json={"listing_id": listing["id"], "pay_with": "loan", "application_id": "BOC-LOA-0001"},
    )
    assert again.status_code == 409  # one purchase per loan


def test_unknown_listing_is_404(client):
    connect(client)
    r = client.post("/marketplace/orders", json={"listing_id": "nope", "pay_with": "cash"})
    assert r.status_code == 404


@pytest.mark.parametrize(
    "text,lang", [("I want to buy a laptop", "en"), ("θέλω να αγοράσω λάπτοπ", "el")]
)
def test_assistant_shows_marketplace_offers_first(client, text, lang):
    connect(client)
    r = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": text}],
            "workspace": "personal",
            "lang": lang,
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert "Jinius Marketplace" in d["reply"], d
    buys = [a for a in d["actions"] if a.get("path") == "/marketplace/orders"]
    assert buys and all(a["body"]["pay_with"] == "cash" and a["confirm"] for a in buys)
