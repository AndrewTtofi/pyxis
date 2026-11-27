"""Reports page: six months of history, honest totals, and the demo bakery's patterns."""

from datetime import date

from app.integrations.bank.base import Transaction
from app.routers.reports import card_sales_by_day, daily_trend, report_months, supplier_name


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def reports(client):
    r = client.get("/reports")
    assert r.status_code == 200, r.text
    return r.json()


def tx(d: date, cents: int, desc: str) -> Transaction:
    return Transaction(
        transaction_id=f"{d}{desc}",
        account_id="A",
        amount_cents=cents,
        currency="EUR",
        description=desc,
        posting_date=d,
    )


def test_needs_a_bank_connection(client):
    assert client.get("/reports").status_code == 409


def test_months_cover_the_history_and_add_up(client):
    connect(client)
    data = reports(client)
    months = data["months"]
    assert [m["month"] for m in months] == [
        "2026-06",
        "2026-07",
        "2026-08",
        "2026-09",
        "2026-10",
        "2026-11",
    ]
    assert [m["partial"] for m in months] == [False] * 5 + [True]
    assert months[-1]["end"] == "2026-11-26"  # yesterday: today's money isn't in yet
    for m in months:
        assert m["net_cents"] == m["in_cents"] + m["out_cents"]
        assert m["out_cents"] <= m["running_costs_cents"] < 0
        if not m["partial"]:
            assert m["expected_in_cents"] == m["expected_out_cents"] == 0
    # November so far has paid the quarterly bulk order, and payroll is still to come: the
    # forecast says so.
    nov = months[-1]
    assert nov["in_cents"] > -nov["running_costs_cents"] - 770_000  # trading is in the black
    assert nov["expected_out_cents"] <= -800_000
    assert nov["net_cents"] + nov["expected_in_cents"] + nov["expected_out_cents"] < 0


def test_spending_by_category(client):
    connect(client)
    periods = {p["key"]: p for p in reports(client)["spending"]}
    assert set(periods) == {"last_month", "last_3_months", "six_months"}
    assert periods["last_month"]["start"] == "2026-10-01"
    assert periods["last_3_months"]["start"] == "2026-08-01"
    assert periods["six_months"]["end"] == "2026-11-26"
    for p in periods.values():
        cats = p["categories"]
        amounts = [c["amount_cents"] for c in cats]
        assert amounts == sorted(amounts, reverse=True)
        assert sum(amounts) == p["total_out_cents"]
        assert abs(sum(c["share"] for c in cats) - 1) < 1e-9
    assert periods["last_month"]["categories"][0]["category"] == "payroll"
    assert "vat" in {c["category"] for c in periods["last_3_months"]["categories"]}


def test_sales_patterns(client):
    connect(client)
    data = reports(client)
    days = data["weekdays"]
    assert [d["weekday"] for d in days] == list(range(7))
    best = max(days, key=lambda d: d["average_cents"])
    assert best["weekday"] == 5  # Saturday, the bakery's big day
    assert all(d["days"] >= 25 for d in days)

    daily = data["daily"]
    assert len(daily) == 91
    assert daily[-1]["date"] == "2026-11-25"  # sold on the 25th, settled on the 26th
    assert all(d["average_7d_cents"] is not None for d in daily)


def test_customers_suppliers_and_key_figures(client):
    connect(client)
    data = reports(client)
    customers = data["customers"]
    assert customers[0]["name"] == "Ledra Avenue Hotel"
    assert customers[0]["overdue_cents"] == 192_000
    assert customers[0]["avg_days_late"] > 25
    assert abs(sum(c["share"] for c in customers) - 1) < 1e-9

    suppliers = data["suppliers"]
    assert suppliers[0]["name"] == "Pentadaktylos Flour Mills Ltd"
    assert {s["name"] for s in suppliers} >= {"Troodos Dairy Co-op", "Lemesos Packaging Ltd"}

    k = data["key"]
    assert k["full_months"] == 5
    assert k["balance_cents"] == 1_100_000
    assert k["runway_days"] == k["balance_cents"] // k["avg_daily_out_cents"]
    assert k["avg_left_cents"] == k["avg_sales_cents"] - k["avg_running_costs_cents"]
    assert 0 < k["supplier_share"] < 1
    assert k["payment_terms_days"] == 30
    assert k["avg_days_to_pay"] > 30  # the hotel and the café pull the average past terms
    assert k["overdue_cents"] == 192_000 + 86_000


def test_months_skip_a_half_month_at_the_start():
    months = report_months(date(2026, 5, 28), date(2026, 7, 10))
    assert [(s.isoformat(), e.isoformat(), p) for s, e, p in months] == [
        ("2026-06-01", "2026-06-30", False),
        ("2026-07-01", "2026-07-09", True),
    ]
    assert report_months(date(2026, 6, 1), date(2026, 7, 1))[0][0] == date(2026, 6, 1)


def test_card_sales_count_on_the_day_they_were_made():
    history = [
        tx(date(2026, 11, 2), 10_000, "JCC card settlement"),
        tx(date(2026, 11, 2), -5_000, "Troodos Dairy Co-op"),
    ]
    assert card_sales_by_day(history) == {date(2026, 11, 1): 10_000}
    trend = daily_trend({date(2026, 11, 1): 700}, date(2026, 11, 1), 1)
    assert trend[0].average_7d_cents is None  # fewer than 7 days of history
    assert supplier_name("Lemesos Packaging Ltd, inv 202611") == "Lemesos Packaging Ltd"
