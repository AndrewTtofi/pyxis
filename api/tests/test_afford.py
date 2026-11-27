""" "Can I afford it?": stateless checks against the live forecast."""

from datetime import date

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AuditLog, PlanAdjustment
from app.routers.afford import add_months, judge, schedule, suffix_min, with_purchase


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def close_the_gap(client):
    """The demo after the pitch's key moment: plan approved and the loan taken."""
    for p in client.post("/agents/run").json():
        client.post(f"/proposals/{p['id']}/approve")
    offer = next(p for p in client.get("/proposals").json() if p["kind"] == "financing.offer")
    client.post(f"/proposals/{offer['id']}/approve")
    assert client.get("/forecast").json()["summary"]["gap_cents"] == 0


def grant(client, cents):
    r = client.post(
        "/cashflow/what-ifs",
        json={"kind": "one_off", "on_date": "2026-12-01", "amount_cents": cents, "label": "Grant"},
    )
    assert r.status_code == 201, r.text


def check(client, **body):
    body.setdefault("label", "New deck oven")
    r = client.post("/afford/check", json=body)
    assert r.status_code == 200, r.text
    return r.json()


# ---- Pure helpers ------------------------------------------------------------------
def test_schedule_splits_monthly_and_keeps_every_cent():
    plan = schedule(650_002, date(2026, 12, 31), 3)
    assert [d for d, _ in plan] == [date(2026, 12, 31), date(2027, 1, 31), date(2027, 2, 28)]
    assert sum(c for _, c in plan) == 650_002
    assert plan[0][1] == 216_668 and plan[1][1] == plan[2][1] == 216_667
    assert add_months(date(2027, 11, 15), 2) == date(2028, 1, 15)


def test_with_purchase_and_judge():
    today = date(2026, 11, 27)
    balances = [5_000_00, 3_000_00, 1_500_00, 4_000_00]
    path = with_purchase(balances, today, [(date(2026, 11, 28), 1_000_00)])
    assert path == [5_000_00, 2_000_00, 500_00, 3_000_00]
    assert judge(path, 1, 1_000_00) == ("tight", 500_00, 2)
    assert judge(path, 3, 1_000_00) == ("yes", 3_000_00, 3)
    assert judge(with_purchase(balances, today, [(today, 2_000_00)]), 0, 0)[0] == "no"
    assert suffix_min([5, 3, 4, 1, 2]) == [1, 1, 1, 1, 2]


# ---- Endpoint ----------------------------------------------------------------------
def test_needs_a_bank_connection(client):
    r = client.post(
        "/afford/check", json={"label": "Oven", "amount_cents": 1000, "start_date": "2026-12-01"}
    )
    assert r.status_code == 409


def test_validates_input(client):
    connect(client)
    base = {"label": "Oven", "amount_cents": 650_000, "start_date": "2026-12-15"}
    for bad in (
        {"amount_cents": 0},
        {"label": "  "},
        {"start_date": "2026-11-01"},
        {"start_date": "2027-06-01"},
        {"instalments": 13},
    ):
        assert client.post("/afford/check", json={**base, **bad}).status_code == 422


def test_before_the_plan_any_purchase_deepens_the_february_gap(client):
    connect(client)
    fc = client.get("/forecast").json()["summary"]
    d = check(client, amount_cents=650_000, start_date="2026-12-15")
    assert d["verdict"] == "no" and d["already_short"]
    assert d["current_lowest"]["cents"] == fc["lowest_balance_cents"]
    assert d["current_worst"]["cents"] == fc["lowest_balance_cents"] < 0
    assert d["worst"]["cents"] == fc["lowest_balance_cents"] - 650_000
    assert d["short_cents"] == -d["worst"]["cents"]
    assert "already heading for a shortfall" in d["detail_en"]
    assert "Ήδη οδεύετε" in d["detail_el"]
    assert d["headline_en"] == "Not yet." and d["headline_el"] == "Όχι ακόμα."
    # The words name what lands around the worst day
    assert "VAT" in d["detail_en"] or "Flour" in d["detail_en"]


def test_check_is_a_real_forecast_run_and_saves_nothing(client):
    connect(client)
    close_the_gap(client)
    with SessionLocal() as db:
        before = (
            db.scalar(select(func.count()).select_from(PlanAdjustment)),
            db.scalar(select(func.count()).select_from(AuditLog)),
        )
    d = check(client, amount_cents=360_000, start_date="2026-12-01", instalments=3)
    with SessionLocal() as db:
        after = (
            db.scalar(select(func.count()).select_from(PlanAdjustment)),
            db.scalar(select(func.count()).select_from(AuditLog)),
        )
    assert before == after
    assert client.get("/forecast").json()["summary"]["gap_cents"] == 0

    # The "with" line is the current line minus what's been paid so far, day by day.
    assert [p["amount_cents"] for p in d["payments"]] == [120_000] * 3
    paid = 0
    due = {p["date"]: p["amount_cents"] for p in d["payments"]}
    for p in d["points"]:
        paid += due.get(p["date"], 0)
        assert p["with_cents"] == p["current_cents"] - paid
    fc = client.get("/forecast").json()["points"]
    assert [p["balance_cents"] for p in fc] == [p["current_cents"] for p in d["points"]]


def test_after_the_plan_small_is_tight_and_big_is_not_yet_with_alternatives(client):
    connect(client)
    close_the_gap(client)
    low = client.get("/forecast").json()["summary"]["lowest_balance_cents"]
    assert 0 < low < 100_000  # the loan closes the gap with little to spare

    small = check(client, amount_cents=20_000, start_date="2026-12-10")
    assert small["verdict"] == "tight"
    assert small["floor_cents"] == 100_000 and small["buffer_cents"] == 0
    assert "below €1,000" in small["detail_en"]

    big = check(client, amount_cents=650_000, start_date="2026-12-15")
    assert big["verdict"] == "no" and not big["already_short"]
    assert big["short_cents"] == 650_000 - low
    assert f"short on {date.fromisoformat(big['worst']['date']).day} February" in big["detail_en"]
    kinds = {a["kind"]: a for a in big["alternatives"]}
    # Nothing fits comfortably in 90 days, so Pyxis says how much extra cash would.
    fin = kinds["financing"]
    assert fin["amount_cents"] >= 650_000 - low + 100_000 - 100
    assert fin["amount_cents"] % 10_000 == 0
    assert "smaller" in kinds and kinds["smaller"]["verdict"] == "tight"
    assert kinds["smaller"]["amount_cents"] <= low


def test_a_comfortable_purchase_is_a_yes(client):
    connect(client)
    close_the_gap(client)
    # A one-off income what-if gives room; a purchase smaller than it is a clear yes.
    grant(client, 1_000_000)
    d = check(client, label="New deck oven", amount_cents=650_000, start_date="2026-12-15")
    assert d["verdict"] == "yes" and d["alternatives"] == []
    assert d["headline_en"] == "Yes, you can afford it."
    assert d["reasons_en"][-1].endswith("including Pyxis's approved plan and your what-ifs.")
    assert d["earliest_comfortable_date"] == "2026-12-01"  # once the grant is in (payroll first)


def test_buffer_raises_the_bar_and_split_can_help(client):
    connect(client)
    close_the_gap(client)
    grant(client, 800_000)
    profile = client.get("/profile").json()
    client.put("/profile", json={**profile, "cash_buffer_cents": 300_000})
    d = check(client, amount_cents=650_000, start_date="2026-12-15")
    assert d["floor_cents"] == 300_000
    assert d["verdict"] in ("tight", "no")
    assert "safety buffer" in d["detail_en"]
    split = next((a for a in d["alternatives"] if a["kind"] == "split"), None)
    if split:
        again = check(
            client,
            amount_cents=650_000,
            start_date=split["start_date"],
            instalments=split["instalments"],
        )
        assert again["verdict"] == split["verdict"]
        assert again["worst"]["cents"] == split["worst_cents"]


def test_instalments_past_the_horizon_are_flagged(client):
    connect(client)
    d = check(client, amount_cents=600_000, start_date="2027-01-15", instalments=6)
    assert d["payments_beyond_horizon"] == 4
    assert [p["in_horizon"] for p in d["payments"]] == [True, True] + [False] * 4
    assert any("beyond the 90 days" in r for r in d["reasons_en"])
    assert any("90 μέρες" in r for r in d["reasons_el"])
