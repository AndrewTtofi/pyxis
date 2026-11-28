"""The path to a goal (app/personal/goal_path.py, app/routers/goal_path.py): how much and by when,
whether it fits, the date with and without the path, and four steps with Bank of Cyprus and
Jinius. Figures come from the API and the engine, not hardcoded."""

import math
from datetime import date

from app.personal import big_goals as B
from app.personal import goal_path as P
from app.routers.financing import PERSONAL_LOAN_APR, monthly_payment

TODAY = date(2026, 11, 27)


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def home(client, start=None):
    if start is None:
        start = client.get("/personal/goals/templates").json()["start_cents"]
    r = client.post(
        "/personal/goals/big",
        json={
            "template": "home",
            "price_cents": 14_000_000,
            "place": "Latsia",
            "start_cents": start,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def path(client, gid):
    r = client.get(f"/personal/goals/{gid}/path")
    assert r.status_code == 200, r.text
    return r.json()


def audits(client):
    return [e["action"] for e in client.get("/audit").json()]


# ---- Pure -------------------------------------------------------------------------------------
def test_dates_match_the_big_goal_rule_and_simple_goals_end_on_the_last_payment():
    assert P.months_to(10_600_00, 390_00) == 28
    assert P.months_to(0, 100) == 0 and P.months_to(100, 0) is None
    # Big: ready for the bank the month after the last payment (as app/personal/big_goals.py).
    assert (
        P.reach_date(TODAY, 28, big=True)
        == B.plan(14_000_000, B.TEMPLATES["home"], 39_000, TODAY, 340_000)["ready_by"]
    )
    # Simple: 8 payments from 1 December end on 1 July.
    assert P.reach_date(TODAY, 8, big=False) == date(2027, 7, 1)
    assert P.reach_date(TODAY, None, big=False) is None


def test_cuts_count_monthly_kinds_only_and_split_open_from_taken():
    sugg = [
        {
            "id": "a",
            "kind": "cancel_subscription",
            "title": "A",
            "title_el": "Α",
            "yearly_saving_cents": 12_000,
            "status": "proposed",
        },
        {
            "id": "idle",
            "kind": "move_idle_cash",
            "title": "I",
            "title_el": "Ι",
            "yearly_saving_cents": 50_000,
            "status": "proposed",
        },
        {
            "id": "b",
            "kind": "budget",
            "title": "B",
            "title_el": "Β",
            "yearly_saving_cents": 24_000,
            "status": "approved",
        },
        {
            "id": "c",
            "kind": "round_up",
            "title": "C",
            "title_el": "Γ",
            "yearly_saving_cents": 6_000,
            "status": "dismissed",
        },
    ]
    offers = [
        {
            "id": "sw-x",
            "category": "groceries",
            "title": "X",
            "title_el": "Χ",
            "saving_year_cents": 36_000,
            "status": "open",
        },
        {
            "id": "sw-car",
            "category": "insurance_car",
            "title": "Car",
            "title_el": "Αυτ",
            "saving_year_cents": 6_000,
            "status": "open",
        },
    ]
    cuts = P.cuts_from(sugg, {}, offers, skip_categories=("insurance_car",))
    assert [(c["id"], c["status"], c["monthly_cents"]) for c in cuts] == [
        ("sw-x", "open", 3_000),
        ("a", "open", 1_000),
        ("b", "taken", 2_000),
    ]
    assert {c["source"] for c in cuts} == {"pyxis", "jinius"}


def test_compute_simple_goal_that_does_not_fit_says_so():
    g = {
        "id": 9,
        "name": "New laptop",
        "target_cents": 90_000,
        "saved_cents": 0,
        "target_date": "2027-03-01",
        "monthly_needed_cents": 22_500,
        "standing_order": None,
    }
    loan = P.personal_loan(90_000) | {"href": "/personal/loans", "application": None}
    cuts = [
        {
            "id": "a",
            "source": "pyxis",
            "title": "A",
            "title_el": "Α",
            "monthly_cents": 5_000,
            "status": "open",
        }
    ]
    p = P.compute(
        g, today=TODAY, capacity=10_000, cuts=cuts, assigned_elsewhere=0, jinius=None, loan=loan
    )
    assert p["affordable"] is False and p["affordable_with_path"] is False
    assert "more than you can put aside" in p["affordable_en"] and p["affordable_el"]
    assert p["planned_cents"] == 10_000  # Pyxis plans what fits
    assert p["reach"]["months_without"] == 9 and p["reach"]["months_with"] == 6
    assert p["reach"]["on_time_without"] is False
    assert [s["id"] for s in p["steps"]] == ["save", "free_up", "boc"]
    boc = p["steps"][-1]
    assert boc["optional"] is True and "indicative" in boc["how"]
    assert loan["monthly_cents"] == monthly_payment(90_000, PERSONAL_LOAN_APR, 12)
    assert p["total"] == 2 and p["done"] == 0


# ---- API: the demo goals ----------------------------------------------------------------------
def test_holiday_goal_path_has_real_numbers(client):
    connect(client)
    s = client.get("/personal/savings").json()
    crete = next(g for g in s["goals"] if g["name"] == "Summer in Crete")
    p = path(client, crete["id"])
    left = crete["target_cents"] - crete["saved_cents"]
    assert p["left_cents"] == left and p["kind"] == "simple"
    assert p["monthly_needed_cents"] == crete["monthly_needed_cents"]
    assert p["affordable"] is True
    assert p["reach"]["months_without"] == math.ceil(left / p["planned_cents"])
    assert p["reach"]["without"] <= crete["target_date"]  # on time without the extras
    assert p["reach"]["months_with"] < p["reach"]["months_without"]  # the cuts make it sooner
    ids = [x["id"] for x in p["steps"]]
    assert ids[:2] == ["save", "free_up"] and ids[-1] == "boc"
    save, free = p["steps"][0], p["steps"][1]
    assert save["status"] == "next" and save["who"] == "boc" and "Bank of Cyprus" in save["brings"]
    assert save["action"]["path"] == f"/personal/goals/{crete['id']}/standing-order"
    assert save["action"]["body"]["amount_cents"] == p["planned_cents"]
    assert free["amount_cents"] == p["to_free_cents"] > 0
    assert {c["source"] for c in free["cuts"]} == {"pyxis", "jinius"}  # Pyxis cuts + Jinius deals
    assert "Jinius" in free["brings"] and "Jinius" in free["brings_el"]
    for st in p["steps"]:
        assert st["title"] and st["title_el"] and st["how_el"] and st["brings_el"]


def test_demo_home_path_keeps_28_months_and_the_steps_make_it_sooner(client):
    connect(client)
    g = home(client)
    p = path(client, g["id"])
    assert g["readiness"]["months_to_ready"] == 28  # the demo story holds
    assert p["reach"]["months_without"] == 28
    assert p["reach"]["without"] == g["readiness"]["ready_date"]
    assert p["reach"]["months_sooner"] >= 6
    assert str(p["reach"]["months_sooner"]) in p["headline_en"]
    assert [s["id"] for s in p["steps"]] == ["save", "free_up", "jinius", "boc"]
    jin, boc = p["steps"][2], p["steps"][3]
    assert jin["who"] == "jinius" and jin["listing"]["category"] == "sofa"
    assert jin["instalments"]["available"] is True and "instalments" in jin["how"]
    loan = g["readiness"]["loan"]
    assert boc["loan"]["monthly_cents"] == loan["monthly_cents"]
    assert "kind=mortgage" in boc["action"]["href"] and f"goal={g['id']}" in boc["action"]["href"]
    assert "indicative" in boc["how"] and "ενδεικτικά" in boc["how_el"]
    assert p["done"] == 0 and p["total"] == 4


def test_steps_tick_off_and_free_up_adds_a_second_standing_order(client):
    connect(client)
    g = home(client)
    gid = g["id"]
    before = path(client, gid)
    r = client.post(
        f"/personal/goals/{gid}/standing-order", json={"amount_cents": before["planned_cents"]}
    )
    assert r.status_code == 200, r.text
    p = path(client, gid)
    assert p["steps"][0]["status"] == "done" and p["steps"][1]["status"] == "next"
    to_free = p["to_free_cents"]
    r = client.post(f"/personal/goals/{gid}/path/free-up", json={})
    assert r.status_code == 200, r.text
    after = r.json()
    assert after["steps"][1]["status"] == "done" and after["to_free_cents"] == 0
    assert after["done"] == 2 and after["steps"][2]["status"] == "next"
    raw = next(x for x in client.get("/personal/savings").json()["goals"] if x["id"] == gid)
    extra = raw["path"]["extra_orders"][0]
    assert extra["amount_cents"] == to_free and extra["reference"]
    # Readiness counts the freed money: sooner than the plain 28 months.
    ready = client.get(f"/personal/goals/{gid}/readiness").json()
    assert ready["months_to_ready"] == after["reach"]["months_with"] < 28
    # Every cut was decided by its own endpoint, then the path's own proposal + yes.
    acts = audits(client)
    assert "personal.suggestion.approved" in acts and "offers.switch" in acts
    assert "personal.goal_path.free_up_proposed" in acts and "personal.goal_path.freed_up" in acts
    sugg = client.get("/personal/savings").json()["suggestions"]
    assert all(s["status"] != "proposed" for s in sugg if s["kind"] in P.MONTHLY_KINDS)
    # Nothing left to free up: a second tap is refused.
    again = client.post(f"/personal/goals/{gid}/path/free-up", json={})
    assert again.status_code == 409


def test_freed_money_goes_to_one_goal_only(client):
    connect(client)
    g = home(client)
    assert client.post(f"/personal/goals/{g['id']}/path/free-up", json={}).status_code == 200
    crete = next(x for x in client.get("/personal/savings").json()["goals"] if x["id"] == 1)
    p = path(client, crete["id"])
    assert p["freed_cents"] == 0 and p["steps"][1]["status"] == "done"
    assert p["reach"]["months_with"] == p["reach"]["months_without"]


def test_pick_only_some_cuts(client):
    connect(client)
    p = path(client, 1)
    first = next(c for c in p["steps"][1]["cuts"] if c["source"] == "pyxis")
    r = client.post(
        "/personal/goals/1/path/free-up", json={"suggestion_ids": [first["id"]], "offer_ids": []}
    )
    assert r.status_code == 200, r.text
    out = r.json()
    taken = {c["id"]: c["status"] for c in out["steps"][1]["cuts"]}
    assert taken[first["id"]] == "taken"
    assert sum(1 for s in taken.values() if s == "taken") == 1
    assert out["steps"][1]["status"] != "done"  # more to free up


def test_laptop_goal_offers_jinius_marketplace_and_a_personal_loan(client):
    connect(client)
    r = client.post(
        "/personal/goals",
        json={"name": "New laptop", "target_cents": 90_000, "target_date": "2027-06-01"},
    )
    gid = r.json()["id"]
    p = path(client, gid)
    jin = next(s for s in p["steps"] if s["id"] == "jinius")
    assert jin["listing"]["category"] == "laptop" and jin["listing"]["total_cents"] <= 90_000
    assert jin["action"]["kind"] == "jinius" and jin["optional"] is True
    boc = p["steps"][-1]
    assert boc["optional"] is True and boc["loan"]["amount_cents"] == 90_000
    assert f"goal={gid}" in boc["action"]["href"]


def test_car_goal_jinius_step_is_cheaper_insurance(client):
    connect(client)
    r = client.post("/personal/goals/big", json={"template": "car", "price_cents": 1_800_000})
    gid = r.json()["id"]
    p = path(client, gid)
    jin = next(s for s in p["steps"] if s["id"] == "jinius")
    assert jin["action"]["path"].startswith("/offers/savings/") and "Jinius" in jin["brings"]
    assert all(c["id"] != "sw-car-insurance" for c in p["steps"][1]["cuts"])  # not counted twice
    assert "kind=car" in p["steps"][-1]["action"]["href"]


def test_unknown_goal_and_no_bank(client):
    assert client.get("/personal/goals/1/path").status_code == 409
    connect(client)
    assert client.get("/personal/goals/999/path").status_code == 404
    assert client.post("/personal/goals/999/path/free-up", json={}).status_code == 404
