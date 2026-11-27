"""Personal finance (/personal): overview, savings suggestions, goals, investing, reset."""

from datetime import date

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog
from app.personal import engine
from app.personal.scenario import build


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def balance(client, account_id):
    accts = client.get("/personal/overview").json()["accounts"]
    return next(a["balance_cents"] for a in accts if a["id"] == account_id)


def suggestion(client, sid):
    return next(s for s in client.get("/personal/savings").json()["suggestions"] if s["id"] == sid)


def audit_actions():
    with SessionLocal() as db:
        return [(a.actor, a.action) for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]


# ---- Pure engine --------------------------------------------------------------------
def test_scenario_is_deterministic_and_tells_the_story():
    today = date(2026, 11, 27)
    sc = build(today)
    assert sc.transactions and all(t.date <= today for t in sc.transactions)
    state = engine.normalise(None)
    m = engine.metrics(sc, state)
    # Emergency fund about two months against a six-month target; spare cash to move.
    assert 1.5 <= m["emergency"] / m["essentials"] <= 2.5
    assert m["idle"] >= 200_000
    assert 0 < m["investable"] < m["idle"]
    # Round-ups worth roughly €25 a month.
    assert 1_500 <= engine.round_up_estimate(sc) <= 3_500
    ids = {s["id"] for s in engine.candidates(sc, state)}
    assert {
        "sub-netflix-dup",
        "sub-gym-unused",
        "move-idle-cash",
        "round-up",
        "budget-eating-out",
        "sub-disney-plan",
    } <= ids


def test_projection_and_returns():
    p = engine.projection(100_000, 10_000, 2, 5.0)
    assert [r["year"] for r in p] == [0, 1, 2]
    assert p[0]["cash_cents"] == p[0]["invested_cents"] == 100_000
    assert p[2]["invested_cents"] > p[2]["cash_cents"] > 100_000 + 24 * 10_000
    assert engine.expected_return("cautious") < engine.expected_return("balanced")
    assert engine.expected_return("balanced") < engine.expected_return("growth")


# ---- API ----------------------------------------------------------------------------
def test_needs_a_bank_connection(client):
    for path in (
        "/personal/overview",
        "/personal/transactions",
        "/personal/savings",
        "/personal/invest",
    ):
        assert client.get(path).status_code == 409
    assert client.post("/personal/suggestions/round-up/approve").status_code == 409
    assert (
        client.post("/personal/goals/1/contribute", json={"amount_cents": 100}).status_code == 409
    )


def test_overview_shape(client):
    connect(client)
    r = client.get("/personal/overview")
    assert r.status_code == 200, r.text
    o = r.json()
    assert o["person"] == {"name": "Maria Georgiou", "first_name": "Maria"}
    assert o["as_of"] == "2026-11-27"
    kinds = {a["kind"] for a in o["accounts"]}
    assert kinds == {"current", "savings", "card"}
    assert o["net_worth_cents"] == sum(a["balance_cents"] for a in o["accounts"])
    assert next(a for a in o["accounts"] if a["kind"] == "card")["balance_cents"] < 0
    for a in o["accounts"]:
        assert set(a) == {"id", "kind", "name", "name_el", "iban_masked", "balance_cents"}
    m = o["month"]
    assert m["label"] == "2026-11" and m["days_left"] == 3
    assert m["saved_cents"] == m["income_cents"] - m["spent_cents"]
    spent = [c["spent_cents"] for c in o["categories"]]
    assert spent == sorted(spent, reverse=True)
    assert set(o["categories"][0]) == {
        "key",
        "label",
        "label_el",
        "spent_cents",
        "budget_cents",
        "last_month_cents",
    }
    assert [h["month"] for h in o["history"]] == [
        "2026-06",
        "2026-07",
        "2026-08",
        "2026-09",
        "2026-10",
        "2026-11",
    ]
    assert o["upcoming"][0] == {
        "date": "2026-12-01",
        "label": "Rent",
        "label_el": "Ενοίκιο",
        "amount_cents": -85_000,
    }
    assert len(o["insights"]) == 3
    assert all(i["href"] == "/personal/save" and i["title_el"] for i in o["insights"])


def test_transactions_newest_first_and_filter(client):
    connect(client)
    rows = client.get("/personal/transactions", params={"limit": 20}).json()
    assert len(rows) == 20
    assert [r["date"] for r in rows] == sorted((r["date"] for r in rows), reverse=True)
    assert set(rows[0]) == {"id", "date", "merchant", "category", "amount_cents"}
    groceries = client.get("/personal/transactions", params={"category": "groceries"}).json()
    assert groceries and all(r["category"] == "groceries" for r in groceries)
    assert any(r["merchant"] == "Alphamega" for r in groceries)
    salary = client.get("/personal/transactions", params={"category": "income"}).json()
    assert all(r["amount_cents"] > 0 for r in salary)
    assert client.get("/personal/transactions", params={"category": "nope"}).status_code == 422
    assert client.get("/personal/transactions", params={"limit": 0}).status_code == 422


def test_savings_shape(client):
    connect(client)
    s = client.get("/personal/savings").json()
    ef = s["emergency_fund"]
    assert ef["target_months"] == 6 and 1.5 <= ef["months_covered"] <= 2.5
    assert s["goals"][0]["name"] == "Summer in Crete" and s["goals"][0]["on_track"] is True
    flags = {sub["flag"] for sub in s["subscriptions"]}
    assert {"unused", "duplicate", "price_rise", None} <= flags
    assert s["round_up"] == {
        "enabled": False,
        "monthly_estimate_cents": s["round_up"]["monthly_estimate_cents"],
    }
    for sug in s["suggestions"]:
        assert sug["status"] == "proposed"
        assert sug["title_el"] and sug["body_el"] and sug["action_label_el"]
        assert "payload" not in sug
    savings = [x["yearly_saving_cents"] for x in s["suggestions"]]
    assert savings == sorted(savings, reverse=True)


def test_approve_move_idle_cash_moves_money(client):
    connect(client)
    cur, sav = balance(client, "cur"), balance(client, "sav")
    before = client.get("/personal/savings").json()["emergency_fund"]["months_covered"]
    r = client.post("/personal/suggestions/move-idle-cash/approve")
    assert r.status_code == 200, r.text
    moved = engine.metrics(build(date(2026, 11, 27)), engine.normalise(None))["idle"]
    assert r.json()["status"] == "approved" and r.json()["kind"] == "move_idle_cash"
    assert balance(client, "cur") == cur - moved
    assert balance(client, "sav") == sav + moved
    assert client.get("/personal/savings").json()["emergency_fund"]["months_covered"] > before
    tx = client.get("/personal/transactions", params={"category": "transfers", "limit": 1}).json()
    assert tx[0]["amount_cents"] == -moved and tx[0]["date"] == "2026-11-27"
    # Decided once; the snapshot stays in the list.
    assert client.post("/personal/suggestions/move-idle-cash/approve").status_code == 409
    assert suggestion(client, "move-idle-cash")["status"] == "approved"
    assert ("savings_agent", "personal.suggestion.proposed") in audit_actions()
    assert ("user", "personal.suggestion.approved") in audit_actions()
    # Transfers are not spending.
    o = client.get("/personal/overview").json()
    assert o["insights"] and all(i["id"] != "move-idle-cash" for i in o["insights"])


def test_cancel_subscription(client):
    connect(client)
    upcoming = client.get("/personal/overview").json()["upcoming"]
    assert sum(u["label"] == "Netflix" for u in upcoming) == 2
    r = client.post("/personal/suggestions/sub-netflix-dup/approve")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved"
    upcoming = client.get("/personal/overview").json()["upcoming"]
    assert sum(u["label"] == "Netflix" for u in upcoming) == 1
    s = client.get("/personal/savings").json()
    assert not any(x["flag"] == "duplicate" for x in s["subscriptions"])
    assert suggestion(client, "sub-netflix-dup")["status"] == "approved"


def test_round_up_budget_switch_plan_and_dismiss(client):
    connect(client)
    assert client.post("/personal/suggestions/round-up/approve").status_code == 200
    assert client.get("/personal/savings").json()["round_up"]["enabled"] is True

    assert client.post("/personal/suggestions/budget-eating-out/approve").status_code == 200
    cats = client.get("/personal/overview").json()["categories"]
    assert next(c for c in cats if c["key"] == "eating_out")["budget_cents"] == 15_000

    assert client.post("/personal/suggestions/sub-disney-plan/approve").status_code == 200
    subs = client.get("/personal/savings").json()["subscriptions"]
    assert next(x for x in subs if x["merchant"] == "Disney+")["monthly_cents"] == 599

    r = client.post("/personal/suggestions/sub-gym-unused/dismiss")
    assert r.status_code == 200 and r.json()["status"] == "dismissed"
    assert any(
        x["flag"] == "unused" for x in client.get("/personal/savings").json()["subscriptions"]
    )
    assert client.post("/personal/suggestions/sub-gym-unused/approve").status_code == 409
    assert client.post("/personal/suggestions/nope/approve").status_code == 404
    assert ("user", "personal.suggestion.dismissed") in audit_actions()


def test_goals_create_contribute_delete(client):
    connect(client)
    body = {"name": "  New laptop ", "target_cents": 150_000, "target_date": "2027-05-01"}
    r = client.post("/personal/goals", json=body)
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["name"] == "New laptop" and g["saved_cents"] == 0
    assert g["monthly_needed_cents"] == 150_000 // 6
    assert set(g) == {
        "id",
        "name",
        "target_cents",
        "saved_cents",
        "target_date",
        "monthly_needed_cents",
        "on_track",
        "standing_order",  # B1: None until the owner sets one up
    }

    cur, sav = balance(client, "cur"), balance(client, "sav")
    r = client.post(f"/personal/goals/{g['id']}/contribute", json={"amount_cents": 30_000})
    assert r.status_code == 200, r.text
    assert r.json()["saved_cents"] == 30_000
    assert balance(client, "cur") == cur - 30_000 and balance(client, "sav") == sav + 30_000

    too_much = {"amount_cents": cur * 2}
    assert client.post(f"/personal/goals/{g['id']}/contribute", json=too_much).status_code == 400
    assert (
        client.post("/personal/goals/999/contribute", json={"amount_cents": 1}).status_code == 404
    )

    assert client.delete(f"/personal/goals/{g['id']}").json() == {"ok": True}
    assert [x["id"] for x in client.get("/personal/savings").json()["goals"]] == [1]
    assert client.delete(f"/personal/goals/{g['id']}").status_code == 404

    acts = [a for _, a in audit_actions()]
    assert {"personal.goal.created", "personal.goal.contributed", "personal.goal.deleted"} <= set(
        acts
    )


def test_goal_validation(client):
    connect(client)
    past = {"name": "Past", "target_cents": 10_000, "target_date": "2026-01-01"}
    assert client.post("/personal/goals", json=past).status_code == 422
    blank = {"name": "   ", "target_cents": 10_000, "target_date": "2027-01-01"}
    assert client.post("/personal/goals", json=blank).status_code == 422
    huge = {"name": "Yacht", "target_cents": 10**12, "target_date": "2027-01-01"}
    assert client.post("/personal/goals", json=huge).status_code == 422
    assert client.post("/personal/goals/1/contribute", json={"amount_cents": 0}).status_code == 422


def test_invest_profile_and_orders(client):
    connect(client)
    inv = client.get("/personal/invest").json()
    assert inv["profile"] == {"risk": "balanced", "horizon_years": 10, "monthly_cents": 20_000}
    assert sum(a["pct"] for a in inv["allocation"]) == 100
    assert len(inv["projection"]) == 11 and inv["projection"][0]["year"] == 0
    assert inv["investable_cents"] > 0 and inv["holdings"] == []
    assert inv["disclaimer"] and inv["disclaimer_el"]
    assert {p["id"] for p in inv["products"]} >= {
        "boc-fd-6",
        "boc-fd-12",
        "cy-savings-bond",
        "global-equity-etf",
        "euro-bond-etf",
        "balanced-fund",
    }

    r = client.put(
        "/personal/invest/profile",
        json={"risk": "cautious", "horizon_years": 5, "monthly_cents": 10_000},
    )
    assert r.status_code == 200, r.text
    cautious = r.json()
    assert cautious["profile"]["risk"] == "cautious" and len(cautious["projection"]) == 6
    assert cautious["expected_return_pct"] < inv["expected_return_pct"]
    fits = {p["id"]: p["fits"] for p in cautious["products"]}
    assert fits["boc-fd-12"] and not fits["global-equity-etf"]
    bad = {"risk": "yolo", "horizon_years": 5, "monthly_cents": 0}
    assert client.put("/personal/invest/profile", json=bad).status_code == 422
    bad = {"risk": "growth", "horizon_years": 41, "monthly_cents": 0}
    assert client.put("/personal/invest/profile", json=bad).status_code == 422

    # Below the product minimum
    r = client.post(
        "/personal/invest/orders", json={"product_id": "boc-fd-12", "amount_cents": 50_000}
    )
    assert r.status_code == 422
    # More than the current account holds
    r = client.post(
        "/personal/invest/orders", json={"product_id": "boc-fd-12", "amount_cents": 50_000_000}
    )
    assert r.status_code == 400
    assert (
        client.post(
            "/personal/invest/orders", json={"product_id": "nope", "amount_cents": 100_000}
        ).status_code
        == 404
    )

    cur = balance(client, "cur")
    r = client.post(
        "/personal/invest/orders", json={"product_id": "boc-fd-12", "amount_cents": 100_000}
    )
    assert r.status_code == 200, r.text
    r = client.post(
        "/personal/invest/orders", json={"product_id": "boc-fd-12", "amount_cents": 200_000}
    )
    assert r.json()["holdings"] == [
        {"product_id": "boc-fd-12", "amount_cents": 300_000, "since": "2026-11-27"}
    ]
    assert balance(client, "cur") == cur - 300_000
    o = client.get("/personal/overview").json()
    inv_acct = next(a for a in o["accounts"] if a["kind"] == "investment")
    assert inv_acct["balance_cents"] == 300_000
    assert o["net_worth_cents"] == sum(a["balance_cents"] for a in o["accounts"])
    assert ("invest_agent", "personal.invest.order_prepared") in audit_actions()
    assert ("user", "personal.invest.order_placed") in audit_actions()


def test_demo_reset_resets_personal_state(client):
    connect(client)
    client.post("/personal/suggestions/move-idle-cash/approve")
    client.post(
        "/personal/goals",
        json={"name": "Car", "target_cents": 500_000, "target_date": "2028-01-01"},
    )
    assert client.post("/demo/reset").status_code == 200
    assert client.get("/personal/overview").status_code == 409
    connect(client)
    s = client.get("/personal/savings").json()
    assert [g["name"] for g in s["goals"]] == ["Summer in Crete"]
    assert suggestion(client, "move-idle-cash")["status"] == "proposed"
    assert balance(client, "cur") == 584_000
