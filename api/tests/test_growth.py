"""Growth plan: honest numbers from the history, the loan maths, the win-win, and an application
that never changes the forecast, the plan or the bridge offer."""

from pathlib import Path

import pytest

from app.growth import savings
from app.routers.financing import monthly_payment


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_needs_a_bank_connection(client):
    assert client.get("/financing/growth").status_code == 409
    assert client.post("/financing/growth/apply", json={"levers": ["oven"]}).status_code == 409
    assert client.get("/financing/growth/application").json() is None


def test_plan_adds_up(client):
    connect(client)
    d = client.get("/financing/growth").json()
    assert (
        len(d["months"]) == len(d["baseline_month_cents"]) == len(d["with_plan_month_cents"]) == 12
    )
    assert d["months"][0] == "2026-12"  # DEMO_TODAY is 27 Nov 2026
    levers = {lv["id"]: lv for lv in d["levers"]}
    assert list(levers) == ["oven", "marketplace", "suppliers"]
    assert levers["oven"]["investment_cents"] == 650_000

    loan = d["loan"]
    assert loan["amount_cents"] == 650_000 and loan["term_months"] == 48 and loan["apr"] == 0.069
    assert loan["monthly_cents"] == monthly_payment(650_000, 0.069, 48)
    # €6,500 over 4 years at 6.9%: about €155 a month and under €1,000 of interest in total
    assert 15_000 < loan["monthly_cents"] < 16_000
    assert 90_000 < loan["total_interest_cents"] < 100_000

    s = d["summary"]
    gains = [sum(lv["month_cents"][i] for lv in d["levers"] if lv["included"]) for i in range(12)]
    assert s["gain_year_cents"] == sum(gains) == sum(lv["gain_year_cents"] for lv in d["levers"])
    assert s["repayments_year_cents"] == sum(d["repayments_month_cents"])
    assert s["net_year_cents"] == s["gain_year_cents"] - s["repayments_year_cents"] > 0
    assert s["coverage"] == round(s["gain_year_cents"] / s["repayments_year_cents"], 1) > 1
    assert 1 <= s["payback_months"] <= 48
    for i in range(12):
        expected = d["baseline_month_cents"][i] + gains[i] - d["repayments_month_cents"][i]
        assert d["with_plan_month_cents"][i] == expected
    # Seasonality: December (peak, but the 13th salary) differs from the January lull
    assert d["baseline_month_cents"][0] != d["baseline_month_cents"][1]
    assert d["headline"].startswith("The oven pays for itself") and "€" in d["headline"]
    assert d["headline_el"] and d["disclaimer_el"]
    assert d["win_win"]["business"] and d["win_win"]["bank"]
    for item in d["win_win"]["business"] + d["win_win"]["bank"]:
        assert item["label"] and item["label_el"] and isinstance(item["value_cents"], int)


def test_extra_sales_count_only_at_the_margin(client):
    connect(client)
    d = client.get("/financing/growth", params={"marketplace_month_cents": 100_000}).json()
    mkt = next(lv for lv in d["levers"] if lv["id"] == "marketplace")
    assert mkt["month_cents"][0] == 0  # from month 2
    assert 0 < mkt["month_cents"][1] < 100_000
    assert 0.5 < d["baseline"]["margin_pct"] / 100 < 0.9


def test_assumptions_and_toggles(client):
    connect(client)
    base = client.get("/financing/growth").json()
    oven = next(lv for lv in base["levers"] if lv["id"] == "oven")
    more = client.get("/financing/growth", params={"oven_uplift_pct": 12}).json()
    assert (
        next(lv for lv in more["levers"] if lv["id"] == "oven")["gain_year_cents"]
        > oven["gain_year_cents"]
    )
    no_oven = client.get("/financing/growth", params={"include_oven": "false"}).json()
    assert no_oven["loan"]["amount_cents"] == 0 and no_oven["summary"]["coverage"] is None
    assert no_oven["summary"]["repayments_year_cents"] == 0
    # Without the new oven, any oven-service saving from Tenders counts again (never twice).
    assert no_oven["summary"]["gain_year_cents"] >= (
        base["summary"]["gain_year_cents"] - oven["gain_year_cents"]
    )
    sup = next(lv for lv in no_oven["levers"] if lv["id"] == "suppliers")
    assert sup["assumptions"]["excluded_oven_service_cents"] == 0
    assert client.get("/financing/growth", params={"oven_uplift_pct": 90}).status_code == 422


def test_suppliers_lever_is_zero_without_the_offers_feature(client, monkeypatch):
    connect(client)
    monkeypatch.setattr(savings, "_offers_module_present", lambda: False)
    d = client.get("/financing/growth").json()
    sup = next(lv for lv in d["levers"] if lv["id"] == "suppliers")
    assert sup["gain_year_cents"] == 0 and sup["source"] == "unavailable"
    assert "€0" in sup["detail"] and sup["detail_el"]


def test_apply_records_without_touching_the_forecast(client):
    connect(client)
    client.post("/agents/run")
    forecast = client.get("/forecast").json()["summary"]
    proposals = client.get("/proposals").json()
    financing = client.get("/financing").json()

    res = client.post("/financing/growth/apply", json={"levers": ["suppliers", "oven", "oven"]})
    assert res.status_code == 200
    app_ = res.json()
    assert app_["status"] == "submitted" and app_["ref"].startswith("GRW-")
    assert app_["levers"] == ["oven", "suppliers"]
    assert app_["loan_amount_cents"] == 650_000
    assert "2 working days" in app_["message"] and app_["message_el"]
    assert client.get("/financing/growth/application").json()["ref"] == app_["ref"]

    audit = client.get("/audit").json()
    entries = audit if isinstance(audit, list) else audit.get("entries", audit.get("items", []))
    assert any(e["action"] == "growth.apply" and e["actor"] == "user" for e in entries)

    assert client.get("/forecast").json()["summary"] == forecast
    assert client.get("/proposals").json() == proposals
    assert client.get("/financing").json() == financing

    client.post("/demo/reset")
    assert client.get("/financing/growth/application").json() is None


@pytest.mark.parametrize("levers", [[], ["bakery"]])
def test_apply_validates_levers(client, levers):
    connect(client)
    assert client.post("/financing/growth/apply", json={"levers": levers}).status_code == 422


def test_old_migrations_stay_frozen_across_the_rename():
    """Applied migrations are never rewritten; only the rename migration introduces the new name."""
    versions = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    rename = "d8f1a6c3e5b2_rename_audit_delete_setting.py"
    for f in versions.glob("*.py"):
        if f.name != rename:
            assert "pyxis" not in f.read_text().lower(), f.name
    assert "pyxis.allow_audit_delete" in (versions / rename).read_text()


# --- The 12-month path on the overview ------------------------------------------------------
def test_path_needs_a_bank_connection(client):
    assert client.get("/financing/growth/path").status_code == 409


def test_path_starts_from_today_and_follows_the_daily_forecast(client):
    connect(client)
    d = client.get("/financing/growth/path").json()
    forecast = client.get("/forecast").json()
    pts = d["points"]
    assert pts[0]["date"] == "2026-11-27"
    opening = forecast["summary"]["opening_balance_cents"]
    assert pts[0]["as_is_cents"] == pts[0]["plan_cents"] == pts[0]["growth_cents"] == opening
    # Today, 12 month-ends (Dec..Nov) and the February low point from the forecast
    dates = [p["date"] for p in pts]
    assert dates[-1] == "2027-11-30" and "2026-12-31" in dates and "2027-02-28" in dates
    assert "2027-02-12" in dates and len(pts) == 14
    # Where the daily forecast exists, the path is the forecast
    daily = {p["date"]: p for p in forecast["points"]}
    for p in pts[1:]:
        if p["source"] == "forecast":
            assert p["as_is_cents"] == daily[p["date"]]["baseline_cents"]
            assert p["plan_cents"] == daily[p["date"]]["balance_cents"]
    dip = next(p for p in pts if p["date"] == "2027-02-12")
    assert dip["as_is_cents"] == forecast["summary"]["baseline_lowest_cents"] < 0
    assert {p["source"] for p in pts} == {"forecast", "estimate"}
    # Over the year the growth line adds exactly the plan's net extra cash
    last = pts[-1]
    assert last["growth_cents"] - last["plan_cents"] == d["summary"]["net_year_cents"] > 0
    assert last["growth_cents"] > last["plan_cents"] >= last["as_is_cents"]
    assert d["plan_applied"] is False and d["bridge_applied"] is False
    assert d["application"] is None and d["levers"] == ["oven", "marketplace", "suppliers"]
    assert {i["id"] for i in d["win_win"]["bank"]} >= {"interest", "lending", "marketplace"}


def test_path_explains_the_dip_in_growth_terms(client):
    connect(client)
    why = client.get("/financing/growth/path").json()["why"]
    assert why["busiest_month"] == 12 and why["busiest_month_uplift_pct"] == 32
    assert 30 < why["peak_share_pct"] < 40
    assert why["big_bill_supplier"] == "Pentadaktylos Flour Mills Ltd"
    assert why["big_bill_date"] == "2027-02-12" and why["big_bill_cents"] == 840_000
    assert why["vat_date"] == "2027-02-10" and why["vat_cents"] > 0
    assert why["overdue_cents"] > 0


def test_path_after_the_plan_the_bridge_and_the_growth_application(client):
    connect(client)
    for p in client.post("/agents/run").json():
        if p["agent"] != "financing":
            client.post(f"/proposals/{p['id']}/approve")
    offer = next(
        p
        for p in client.get("/proposals").json()
        if p["agent"] == "financing" and p["status"] == "proposed"
    )
    client.post(f"/proposals/{offer['id']}/approve")
    d = client.get("/financing/growth/path").json()
    assert d["plan_applied"] and d["bridge_applied"]
    # With the plan and the bridge the balance stays above zero all year; growth rises above it
    assert all(p["plan_cents"] >= 0 for p in d["points"])
    assert d["points"][-1]["growth_cents"] > d["points"][1]["growth_cents"]
    forecast = client.get("/forecast").json()["summary"]

    client.post("/financing/growth/apply", json={"levers": ["oven", "marketplace", "suppliers"]})
    after = client.get("/financing/growth/path").json()
    assert after["application"]["ref"].startswith("GRW-")
    assert after["points"] == d["points"]  # applying never changes the numbers
    assert client.get("/forecast").json()["summary"] == forecast

    # The growth line counts only the levers applied for
    client.post("/financing/growth/apply", json={"levers": ["marketplace"]})
    only = client.get("/financing/growth/path").json()
    assert only["levers"] == ["marketplace"] and only["loan"]["amount_cents"] == 0
    assert only["points"][-1]["growth_cents"] < after["points"][-1]["growth_cents"]
