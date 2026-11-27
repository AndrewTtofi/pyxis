"""Business inventory: equipment and stock, upcoming needs, and cash vs loan vs Jinius options.

Assertions lean on values the API derives (bills, the growth plan, the forecast), so retuning the
demo numbers later doesn't break them.
"""

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.growth.plan import EQUIPMENT_APR, EQUIPMENT_TERM, OVEN_PRICE_CENTS
from app.models import AuditLog, InventoryState, PlanAdjustment


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def needs(client) -> dict:
    r = client.get("/inventory/needs")
    assert r.status_code == 200, r.text
    return r.json()


def need(client, need_id: str) -> dict:
    return next(n for n in needs(client)["needs"] if n["id"] == need_id)


def option(n: dict, kind: str) -> dict | None:
    return next((o for o in n["options"] if o["kind"] == kind), None)


def actions() -> list[str]:
    with SessionLocal() as db:
        return [a.action for a in db.scalars(select(AuditLog).order_by(AuditLog.id)).all()]


def grant(client, cents: int):
    today = date.fromisoformat(client.get("/inventory").json()["today"])
    r = client.post(
        "/cashflow/what-ifs",
        json={"kind": "one_off", "on_date": (today + timedelta(days=1)).isoformat(),
              "amount_cents": cents, "label": "Grant"},
    )  # fmt: skip
    assert r.status_code == 201, r.text


def close_the_gap(client):
    for p in client.post("/agents/run").json():
        client.post(f"/proposals/{p['id']}/approve")
    offer = next(p for p in client.get("/proposals").json() if p["kind"] == "financing.offer")
    client.post(f"/proposals/{offer['id']}/approve")


@pytest.mark.parametrize(
    "method,path",
    [("get", "/inventory"), ("get", "/inventory/needs"), ("post", "/inventory/needs/x/pay")],
)
def test_needs_a_bank_connection(client, method, path):
    assert getattr(client, method)(path).status_code == 409


def test_equipment_and_stock_tie_to_the_scenario(client):
    connect(client)
    inv = client.get("/inventory").json()
    kinds = {a["kind"] for a in inv["assets"]}
    assert {"oven", "mixer", "fridge", "proofer", "van", "pos"} <= kinds
    oven = next(a for a in inv["assets"] if a["kind"] == "oven")
    events = client.get("/forecast").json()["events"]
    kition = next(e for e in events if e["source"] == "bill:BILL-0103")
    assert oven["next_service"] == kition["date"] and oven["service_bill_id"] == "BILL-0103"
    assert oven["service_provider"] == "Kition Oven Services"
    assert oven["service_trend_pct"] > 0  # every visit dearer than the last
    assert 0 < oven["years_left"] < 1
    for key in ("purchase_date", "purchase_price_cents", "expected_life_years", "condition",
                "warranty_until", "energy_kwh_day", "book_value_cents"):  # fmt: skip
        assert key in oven

    stock = {s["category"]: s for s in inv["stock"]}
    assert {"flour", "semolina", "butter", "eggs", "sugar", "packaging"} <= set(stock)
    flour = stock["flour"]
    assert flour["usage_per_day"] > 0 and "Pentadaktylos" in flour["usage_basis"]
    assert flour["days_cover"] == pytest.approx(flour["level"] / flour["usage_per_day"], abs=0.2)
    assert flour["supplier"] == "Pentadaktylos Flour Mills Ltd"
    assert inv["totals"]["stock_value_cents"] == sum(s["value_cents"] for s in inv["stock"])


def test_needs_detection(client):
    connect(client)
    d = needs(client)
    by_id = {n["id"]: n for n in d["needs"]}
    # The oven's quarterly service is the scenario's booked Kition bill, already in the forecast.
    svc = by_id["svc-asset-oven"]
    assert (
        svc["in_forecast"] and svc["bill_id"] == "BILL-0103" and svc["recommendation"] == "in_plan"
    )
    assert not option(svc, "cash")["enabled"]
    # End of life with rising service costs: plan the replacement.
    assert by_id["eol-asset-oven"]["kind"] == "replace"
    # A fault under warranty is a free fix.
    assert by_id["fix-asset-proofer"]["cost_cents"] == 0
    # Stock that runs out before the next booked delivery; flour doesn't (its delivery is booked).
    inv = {s["category"]: s for s in client.get("/inventory").json()["stock"]}
    for s in inv.values():
        flagged = f"stock-{s['id'].removeprefix('stock-')}" in by_id
        assert flagged == (s["status"] == "reorder")
    assert inv["flour"]["status"] != "reorder" and inv["flour"]["next_delivery_bill_id"]
    semo = by_id["stock-semolina"]
    assert (
        semo["quantity"] > 0
        and semo["cost_cents"] == semo["quantity"] * inv["semolina"]["unit_price_cents"]
    )
    assert [n["date"] for n in d["needs"]] == sorted(n["date"] for n in d["needs"])


def test_cash_versus_loan_rule(client):
    connect(client)
    for n in needs(client)["needs"]:
        cash = n["cash"]
        loan = option(n, "loan")
        if cash and cash["verdict"] == "yes":
            assert loan is None, n["id"]  # never a loan when cash covers it with the buffer intact
        if loan:
            assert n["cost_cents"] >= 100_000 and not n["in_forecast"]
            assert option(n, "cash")["enabled"] is False
    oven = need(client, "eol-asset-oven")
    assert oven["recommendation"] == "loan" and option(oven, "loan")

    grant(client, OVEN_PRICE_CENTS * 4)  # plenty of cash: now the oven is a cash purchase
    oven = need(client, "eol-asset-oven")
    assert oven["cash"]["verdict"] == "yes" and oven["recommendation"] == "cash"
    assert option(oven, "loan") is None and option(oven, "cash")["enabled"]


def test_free_fixes_come_first(client):
    connect(client)
    fix = need(client, "fix-asset-proofer")
    assert fix["recommendation"] == "free_fix" and fix["options"][0]["kind"] == "free_fix"
    forecast = client.get("/forecast").json()["summary"]
    r = client.post(fix["options"][0]["path"])
    assert r.status_code == 200 and r.json()["status"] == "claimed"
    assert need(client, "fix-asset-proofer")["status"] == "claimed"
    assert client.post(fix["options"][0]["path"]).status_code == 409
    assert "inventory.warranty_claim" in actions()
    assert client.get("/forecast").json()["summary"] == forecast
    # A cheaper same-quality supplier (Jinius Tenders) is listed before cash for the oven service.
    svc = need(client, "svc-asset-oven")
    kinds = [o["kind"] for o in svc["options"]]
    assert kinds.index("jinius_tender") < kinds.index("cash")


def test_oven_matches_the_growth_plan(client):
    connect(client)
    plan = client.get("/financing/growth").json()
    oven_lever = next(lv for lv in plan["levers"] if lv["id"] == "oven")
    oven = need(client, "eol-asset-oven")
    assert oven["cost_cents"] == oven_lever["investment_cents"] == OVEN_PRICE_CENTS
    assert oven["date"] == plan["loan"]["payout_date"]
    loan = option(oven, "loan")
    assert loan["apr"] == plan["loan"]["apr"] == EQUIPMENT_APR
    assert loan["term_months"] == plan["loan"]["term_months"] == EQUIPMENT_TERM
    assert loan["monthly_cents"] == plan["loan"]["monthly_cents"]
    assert loan["growth_plan"] is True
    # The plain sentence quotes the growth plan's own payback, not a figure of its own.
    if plan["summary"]["payback_months"]:
        assert f"pays for itself in {plan['summary']['payback_months']} months" in oven["plain"]
    assert oven["primary"] == "loan" and oven["level"] in ("now", "soon")
    buy = option(oven, "jinius_buy")
    first = buy["listings"][0]
    assert first["growth_plan"] and first["price_cents"] == oven["cost_cents"]
    # Same quality or an upgrade, never worse: no smaller deck ovens and no convection ovens.
    for x in buy["listings"]:
        assert x["same_quality"] or x["upgrade"]
        assert x["marketplace"] == "jinius"


def test_loan_quote_goes_to_the_loans_feature(client):
    connect(client)
    loan = option(need(client, "eol-asset-oven"), "loan")
    if not loan["quote_available"]:
        assert loan["enabled"] is False and loan["note"]
        return
    r = client.post(loan["path"], json=loan["body"])
    assert r.status_code == 200, r.text
    assert r.json()["amount_cents"] == OVEN_PRICE_CENTS


def test_jinius_tenders_and_marketplace(client):
    connect(client)
    forecast = client.get("/forecast").json()["summary"]
    semo = need(client, "stock-semolina")
    tender = option(semo, "jinius_tender")
    assert tender["path"].startswith("/offers/savings/")  # the existing switch/tender flow
    r = client.post(tender["path"])
    assert r.status_code == 200 and r.json()["tender_id"]
    after = option(need(client, "stock-semolina"), "jinius_tender")
    assert after["requested"] and not after["enabled"]
    assert any(
        t["tender_id"] == r.json()["tender_id"]
        for t in client.get("/jinius/tenders").json()["items"]
    )

    oven = need(client, "eol-asset-oven")
    buy = option(oven, "jinius_buy")
    r = client.post(buy["path"], json={"listing_id": "nope"})
    assert r.status_code == 404
    r = client.post(buy["path"], json={"listing_id": buy["listings"][0]["id"]})
    assert r.status_code == 200 and r.json()["status"] == "ordered"
    assert need(client, "eol-asset-oven")["status"] == "ordered"
    assert {"offers.switch", "inventory.jinius_order"} <= set(actions())
    # Quotes and order requests are not payments: the forecast hasn't moved.
    assert client.get("/forecast").json()["summary"] == forecast


def test_own_tender_when_there_is_no_cost_cut(client):
    connect(client)
    semo = need(client, "stock-semolina")
    saving_path = option(semo, "jinius_tender")["path"]
    client.post(saving_path.replace("/switch", "/dismiss"))  # no switch left: Pyxis asks itself
    tender = option(need(client, "stock-semolina"), "jinius_tender")
    assert tender["path"] == "/inventory/needs/stock-semolina/tender" and tender["invitees"]
    r = client.post(tender["path"])
    assert r.status_code == 200, r.text
    assert client.post(tender["path"]).status_code == 409
    assert "inventory.tender" in actions()
    items = client.get("/jinius/tenders").json()["items"]
    assert any(t["tender_id"] == r.json()["tender_id"] for t in items)


def test_no_forecast_change_until_the_owner_pays(client):
    connect(client)
    before = client.get("/forecast").json()["summary"]
    needs(client)
    client.get("/inventory")
    assert client.get("/forecast").json()["summary"] == before
    with SessionLocal() as db:
        assert db.get(InventoryState, 1) is None  # reads never write

    close_the_gap(client)
    grant(client, 500_000)
    mixer = need(client, "svc-asset-mixer")
    cash = option(mixer, "cash")
    assert cash["enabled"], mixer["cash"]
    last = client.get("/forecast").json()["points"][-1]["balance_cents"]
    r = client.post(cash["path"], json=cash["body"])
    assert r.status_code == 200, r.text
    assert client.post(cash["path"], json=cash["body"]).status_code == 409
    assert (
        client.get("/forecast").json()["points"][-1]["balance_cents"] == last - mixer["cost_cents"]
    )
    with SessionLocal() as db:
        adj = db.scalars(
            select(PlanAdjustment).where(PlanAdjustment.note == "inventory:svc-asset-mixer")
        ).one()
        assert adj.amount_cents == -mixer["cost_cents"] and adj.on_date.isoformat() == cash["date"]
    paid = need(client, "svc-asset-mixer")
    assert paid["status"] == "paid" and paid["in_forecast"]
    assert "inventory.pay_cash" in actions()


def test_pay_is_refused_when_it_breaks_the_buffer(client):
    connect(client)
    oven = need(client, "eol-asset-oven")
    r = client.post(f"/inventory/needs/{oven['id']}/pay", json={"date": oven["date"]})
    assert r.status_code == 409
    assert "inventory.pay_cash" not in actions()


def test_edit_equipment_and_stock(client):
    connect(client)
    r = client.post("/inventory/assets", json={
        "name": "Bread slicer", "kind": "slicer", "purchase_date": "2020-01-10",
        "purchase_price_cents": 90_000, "expected_life_years": 10, "condition": "good",
    })  # fmt: skip
    assert r.status_code == 201, r.text
    aid = r.json()["id"]
    assert (
        client.put(f"/inventory/assets/{aid}", json={"condition": "poor"}).json()["condition"]
        == "poor"
    )
    assert any(n["item_id"] == aid and n["kind"] == "replace" for n in needs(client)["needs"])
    assert client.delete(f"/inventory/assets/{aid}").status_code == 200
    assert client.delete(f"/inventory/assets/{aid}").status_code == 404
    future = (date.today() + timedelta(days=400)).isoformat()
    bad = {
        "name": "X",
        "purchase_date": future,
        "purchase_price_cents": 1,
        "expected_life_years": 1,
    }
    assert client.post("/inventory/assets", json=bad).status_code == 422

    r = client.post("/inventory/stock", json={
        "name": "Sesame", "unit": "kg", "level": 2, "unit_price_cents": 610, "usage_per_day": 1.0,
    })  # fmt: skip
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert r.json()["days_cover"] == 2.0 and r.json()["status"] == "reorder"
    assert client.put(f"/inventory/stock/{sid}", json={"level": 40}).json()["level"] == 40
    assert client.delete(f"/inventory/stock/{sid}").status_code == 200
    log = actions()
    for kind in ("asset", "stock"):
        for verb in ("added", "updated", "removed"):
            assert f"inventory.{kind}.{verb}" in log


def test_demo_reset_clears_inventory(client):
    connect(client)
    client.put("/inventory/stock/stock-flour", json={"level": 1})
    with SessionLocal() as db:
        assert db.get(InventoryState, 1) is not None
    assert client.post("/demo/reset").status_code == 200
    with SessionLocal() as db:
        assert db.get(InventoryState, 1) is None


def test_top_needs_reach_home_next_moves(client):
    connect(client)
    acts = client.get("/actions/next", params={"limit": 20}).json()["actions"]
    inv = [a for a in acts if a["id"].startswith("inventory:")]
    assert inv, [a["id"] for a in acts]
    assert all(a["path"] or a["href"] == "/inventory" for a in inv)


def ask(client, text, lang="en"):
    r = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": text}],
            "workspace": "business",
            "lang": lang,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize(
    "q,lang",
    [("What needs servicing?", "en"), ("Τι χρειάζεται συντήρηση;", "el")],
)
def test_assistant_what_needs_servicing(client, q, lang):
    connect(client)
    body = ask(client, q, lang)
    proofer = need(client, "fix-asset-proofer")
    assert proofer["plain" if lang == "en" else "plain_el"] in body["reply"]
    paths = [a.get("path") for a in body["actions"]]
    assert any(p and p.startswith("/inventory/needs/") for p in paths) or any(
        a.get("href") == "/inventory" for a in body["actions"]
    )


@pytest.mark.parametrize("q,lang", [("Do I need to reorder flour?", "en"),
                                    ("Χρειάζεται να παραγγείλω αλεύρι;", "el")])  # fmt: skip
def test_assistant_reorder_flour(client, q, lang):
    connect(client)
    flour = next(s for s in client.get("/inventory").json()["stock"] if s["category"] == "flour")
    body = ask(client, q, lang)
    assert body["reply"].startswith("No" if lang == "en" else "Όχι")
    assert str(round(flour["days_cover"])) in body["reply"]


@pytest.mark.parametrize("q,lang", [("Should I replace the oven?", "en"),
                                    ("Να αλλάξω τον φούρνο;", "el")])  # fmt: skip
def test_assistant_replace_the_oven(client, q, lang):
    connect(client)
    oven = need(client, "eol-asset-oven")
    body = ask(client, q, lang)
    assert oven["plain" if lang == "en" else "plain_el"] in body["reply"]
    assert any(a.get("href") == "/inventory" for a in body["actions"])
