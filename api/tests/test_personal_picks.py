"""Picked for you on the Jinius Marketplace (interests from personal transactions) and the spending
tips on /personal/spending (one decision card per category, audited when it executes)."""

from dataclasses import replace
from datetime import date, timedelta

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog
from app.opportunities import marketplace
from app.personal import engine, interests
from app.personal.scenario import PersonalScenario, Tx, build

TODAY = date(2026, 11, 27)


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def audit_actions():
    with SessionLocal() as db:
        return [(a.actor, a.action) for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]


def balance(client, account_id):
    accts = client.get("/personal/overview").json()["accounts"]
    return next(a["balance_cents"] for a in accts if a["id"] == account_id)


def tip(client, tid):
    return next(t for t in client.get("/personal/tips").json() if t["id"] == tid)


# ---- Interests (pure) -------------------------------------------------------------------
def test_demo_interests_come_from_what_maria_already_pays():
    found = {i["key"]: i for i in interests.detect(build(TODAY), engine.normalise(None))}
    assert {"fitness", "coffee", "car", "cooking", "music", "movies"} <= set(found)
    gym = found["fitness"]
    assert gym["source"] == "subscription" and gym["merchant"] == "Olympia Fitness Strovolos"
    assert gym["why"] == "You pay Olympia Fitness Strovolos every month: €45."
    assert gym["why_el"].startswith("Πληρώνετε Olympia Fitness Strovolos κάθε μήνα")
    assert "74 days" in gym["note"]  # unused: a gentle note, not a push
    coffee = found["coffee"]
    assert coffee["source"] == "payments" and coffee["times"] >= 3
    assert coffee["merchant"] in ("Coffee Island", "Mikel Coffee", "Costa Coffee")
    assert coffee["monthly_cents"] % 100 == 0
    # Nothing the data doesn't support.
    assert not {"kids", "pets", "cycling"} & set(found)


def test_a_gym_means_gym_towels_and_protein_shakes_first():
    out = interests.picks(build(TODAY), engine.normalise(None), 584_000)
    ids = [x["id"] for x in out["items"]]
    assert ids[:2] == ["jm-fit-towel", "jm-fit-protein"]
    fitness = [x for x in out["items"] if x["interest"] == "fitness"]
    titles = " ".join(x["title"].lower() for x in fitness)
    assert "towel" in titles and "protein" in titles and "shaker" in titles and "shoes" in titles
    for x in out["items"]:
        assert x["why"] and x["why_el"] and x["reason"] and x["reason_el"]
        assert x["title_el"] and x["mock"] is True and x["marketplace"] == "jinius"
        assert x["total_cents"] == x["price_cents"] + x["delivery_fee_cents"]
        assert isinstance(x["price_cents"], int) and x["cash_ok"] is True
    # Interleaved: several interests show up early.
    assert len({x["interest"] for x in out["items"][:8]}) == 4


def test_cancelled_gym_is_no_longer_an_interest():
    state = engine.normalise(None)
    state["cancelled"].append("gym")
    keys = {i["key"] for i in interests.detect(build(TODAY), state)}
    assert "fitness" not in keys
    out = interests.picks(build(TODAY), state)
    assert not any(x["interest"] == "fitness" for x in out["items"])


def test_ordered_listings_are_not_picked_again():
    out = interests.picks(build(TODAY), engine.normalise(None), ordered={"jm-fit-towel"})
    assert out["items"][0]["id"] == "jm-fit-protein"


def _statement(rows: list[tuple[int, str, str, int]]) -> PersonalScenario:
    """A minimal imported-like scenario: (days ago, merchant, category, cents)."""
    txs = [
        Tx(f"i{n}", TODAY - timedelta(days=ago), merchant, cat, cents)
        for n, (ago, merchant, cat, cents) in enumerate(rows, 1)
    ]
    return replace(build(TODAY), transactions=txs, subscriptions=[], demo=False)


def test_other_interests_from_an_imported_statement():
    sc = _statement(
        [
            (5, "Pet Shop Latsia", "shopping", -2_400),
            (40, "Dr Andreou Vet Clinic", "health", -4_500),
            (70, "Pet Shop Latsia", "shopping", -1_900),
            (3, "Little Stars Kindergarten", "bills", -32_000),
            (33, "Little Stars Kindergarten", "bills", -32_000),
            (63, "Little Stars Kindergarten", "bills", -32_000),
            (8, "Bike Hub Nicosia", "leisure", -1_500),
            (20, "Bike Hub Nicosia", "leisure", -900),
            (120, "Bike Hub Nicosia", "leisure", -900),
        ]  # too old: only 2 in 90 days
    )
    state = engine.normalise(None, demo=False)
    keys = {i["key"] for i in interests.detect(sc, state)}
    assert {"pets", "kids"} <= keys
    assert "cycling" not in keys and "fitness" not in keys
    cats = {x["category"] for x in interests.picks(sc, state)["items"]}
    assert {"pets", "kids"} == cats


def test_new_marketplace_categories_are_searchable_in_both_languages():
    for q, cat in [
        ("protein shake", "fitness"),
        ("πρωτεΐνη", "fitness"),
        ("gym towel", "fitness"),
        ("coffee beans", "coffee"),
        ("car phone holder", "car"),
        ("air fryer", "kitchen"),
        ("φριτέζα", "kitchen"),
        ("headphones", "music"),
        ("dog food", "pets"),
        ("bike lights", "cycling"),
        ("bike", "bike"),
        ("laptop", "laptop"),
    ]:
        assert marketplace.detect_category(q) == cat, q
    for x in marketplace.listings():
        assert isinstance(x["price_cents"], int) and x["title_el"], x["id"]


# ---- API ----------------------------------------------------------------------------------
def test_picks_endpoint_and_buying_a_pick_uses_the_marketplace_order(client):
    assert client.get("/personal/picks").status_code == 409  # no bank yet
    connect(client)
    r = client.get("/personal/picks", params={"limit": 6})
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["items"]) == 6 and d["items"][0]["id"] == "jm-fit-towel"
    assert d["balance_cents"] == balance(client, "cur")
    assert d["interests"][0]["key"] == "fitness"
    before = balance(client, "cur")
    o = client.post("/marketplace/orders", json={"listing_id": "jm-fit-towel", "pay_with": "cash"})
    assert o.status_code == 200, o.text
    assert balance(client, "cur") == before - 1_290
    assert ("user", "marketplace.order.placed") in audit_actions()
    # On its way: no longer picked.
    assert client.get("/personal/picks").json()["items"][0]["id"] == "jm-fit-protein"


def test_tips_one_card_per_category_with_one_action(client):
    connect(client)
    rows = client.get("/personal/tips").json()
    by_id = {t["id"]: t for t in rows}
    assert {
        "tip-subs-unused",
        "tip-swap-groceries",
        "tip-eating-goal",
        "tip-fuel-card",
        "tip-coffee-picks",
        "tip-swap-mobile_plan",
    } <= set(by_id)
    for t in rows:
        assert t["status"] == "proposed" and t["title_el"] and t["why_el"] and t["hint_el"]
        assert t["partner"] in ("jinius", "boc", "pyxis")
        assert t["action"]["type"] in ("link", "do") and t["action"]["label_el"]
        assert "payload" not in t
    assert by_id["tip-swap-groceries"]["partner"] == "jinius"
    assert by_id["tip-swap-groceries"]["action"]["href"] == "/personal/offers#save"
    assert by_id["tip-subs-unused"]["title"] == "Subscriptions: 2 you don't use"
    assert by_id["tip-fuel-card"]["partner"] == "boc"
    figures = [t["figure_cents"] for t in rows]
    assert figures == sorted(figures, reverse=True)


def test_eating_out_tip_tops_up_the_goal_and_is_audited(client):
    connect(client)
    t = tip(client, "tip-eating-goal")
    assert t["action"]["type"] == "do" and t["figure"] == "now"
    amount = t["figure_cents"]
    assert amount > 0 and amount % 1_000 == 0
    cur, sav = balance(client, "cur"), balance(client, "sav")
    goal = client.get("/personal/savings").json()["goals"][0]
    r = client.post("/personal/tips/tip-eating-goal/approve")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved" and r.json()["done"]
    assert balance(client, "cur") == cur - amount and balance(client, "sav") == sav + amount
    after = client.get("/personal/savings").json()["goals"][0]
    assert after["saved_cents"] == goal["saved_cents"] + amount
    acts = audit_actions()
    assert ("spending_agent", "personal.tip.proposed") in acts
    assert ("user", "personal.tip.approved") in acts
    assert client.post("/personal/tips/tip-eating-goal/approve").status_code == 409
    assert tip(client, "tip-eating-goal")["status"] == "approved"


def test_fuel_card_request_and_dismiss_and_link_tips(client):
    connect(client)
    cur = balance(client, "cur")
    r = client.post("/personal/tips/tip-fuel-card/approve")
    assert r.status_code == 200 and r.json()["done"].startswith("Sent to Bank of Cyprus")
    assert balance(client, "cur") == cur  # a request: nothing moves
    # A link tip opens a page: nothing to approve, but "Not now" works.
    assert client.post("/personal/tips/tip-swap-groceries/approve").status_code == 400
    d = client.post("/personal/tips/tip-swap-groceries/dismiss")
    assert d.status_code == 200 and d.json()["status"] == "dismissed"
    assert ("user", "personal.tip.dismissed") in audit_actions()
    assert client.post("/personal/tips/nope/dismiss").status_code == 404
    rows = client.get("/personal/tips").json()
    assert [t["status"] for t in rows][-2:] == ["approved", "dismissed"]


def test_tips_follow_other_decisions(client):
    connect(client)
    # Cancel both unused subscriptions on Save: the subscriptions tip goes away.
    for sid in ("sub-netflix-dup", "sub-gym-unused"):
        assert client.post(f"/personal/suggestions/{sid}/approve").status_code == 200
    ids = {t["id"] for t in client.get("/personal/tips").json()}
    assert "tip-subs-unused" not in ids
    # And the cancelled gym is no longer picked for.
    assert not any(
        x["interest"] == "fitness" for x in client.get("/personal/picks").json()["items"]
    )


def test_demo_reset_clears_tip_decisions(client):
    connect(client)
    client.post("/personal/tips/tip-fuel-card/approve")
    client.post("/demo/reset")
    connect(client)
    assert tip(client, "tip-fuel-card")["status"] == "proposed"
