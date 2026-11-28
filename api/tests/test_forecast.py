"""The forecast engine and the demo story it must tell (CONCEPT.md, "The 3-minute demo")."""

from datetime import date, timedelta

import pytest

from app.data import load_data
from app.demo.scenario import CURRENT, build_scenario, vat_due_date
from app.forecast.engine import (
    Adjustments,
    build_forecast,
    categorise,
    customer_delays,
    detect_recurring,
)
from app.signals.smart_nicosia import daily_uplift, signals_for

TODAY = date(2026, 11, 27)


@pytest.fixture(scope="module")
def scenario():
    return build_scenario(TODAY)


UPLIFT = daily_uplift(signals_for("bakery", "Nicosia", TODAY, TODAY + timedelta(days=90)))


def run(s, adj=None):
    adj = adj or Adjustments()
    adj.revenue_uplift = {**UPLIFT, **adj.revenue_uplift}
    return build_forecast(
        today=TODAY,
        opening_balance_cents=s.balances[CURRENT].current_cents,
        history=[t for t in s.transactions if t.account_id == CURRENT],
        invoices=s.invoices,
        bills=s.bills,
        vat_calendar=load_data("vat_calendar.json")["periods"],
        adjustments=adj,
    )


def demo_actions(s) -> Adjustments:
    bulk = next(b for b in s.bills if b.bill_id == "BILL-0201")
    overdue = [i for i in s.invoices if i.status == "overdue"]
    return Adjustments(
        collections={i.invoice_id: TODAY + timedelta(days=12) for i in overdue},
        bill_dates={bulk.bill_id: bulk.due_date + timedelta(days=5)},
    )


def test_vat_due_date_rule():
    assert vat_due_date(date(2026, 12, 31)) == date(2027, 2, 10)
    assert vat_due_date(date(2026, 9, 30)) == date(2026, 11, 10)


def test_baseline_shows_a_february_gap_and_no_earlier_one(scenario):
    f = run(scenario)
    assert len(f.points) == 90
    # The demo story's number: EUR 4,607 short on Friday 12 February (a timing squeeze, not a loss).
    assert (f.lowest_date, f.gap_cents) == (date(2027, 2, 12), 460_713)
    assert 400_000 <= f.gap_cents <= 500_000
    assert f.first_negative_date is not None and f.first_negative_date >= date(2027, 2, 1)
    assert f.vat and f.vat["due"] == "2027-02-10" and f.vat["amount_cents"] > 0


def test_the_gap_is_timing_vat_bulk_order_13th_salary_and_two_late_payers(scenario):
    f = run(scenario)
    bulk = next(b for b in scenario.bills if b.bill_id == "BILL-0201")
    assert bulk.due_date == f.lowest_date  # the quarterly bulk order lands on the low point...
    assert date.fromisoformat(f.vat["due"]) == f.lowest_date - timedelta(days=2)  # ...after VAT
    assert any(e.category == "payroll_13th" and e.date.month == 12 for e in f.events)
    overdue = {i.customer_id for i in scenario.invoices if i.status == "overdue"}
    assert overdue == {"CUS-HOTEL", "CUS-CAFE"} and f.at_risk_cents == 278_000
    # Without those four, February would stay well above zero.
    lumps = bulk.amount_cents + f.vat["amount_cents"] + f.at_risk_cents
    assert f.lowest_balance_cents + lumps > 1_000_000


def test_agent_actions_shrink_but_do_not_close_the_gap(scenario):
    before, after = run(scenario), run(scenario, demo_actions(scenario))
    assert 0 < after.gap_cents < before.gap_cents
    assert 50_000 <= after.gap_cents <= 100_000  # EUR 500 to 1,000 left for the bridge
    assert after.lowest_date == date(2027, 2, 17)
    assert after.at_risk_cents == 0


def test_financing_closes_the_remaining_gap(scenario):
    adj = demo_actions(scenario)
    after = run(scenario, adj)
    adj.extra.append(
        (
            after.first_negative_date - timedelta(days=2),
            after.gap_cents + 100_000,
            "Loan",
            "financing",
        )
    )
    assert run(scenario, adj).gap_cents == 0


def test_thirteenth_salary_and_recurring_costs_are_projected(scenario):
    f = run(scenario)
    assert any(e.category == "payroll_13th" and e.date.month == 12 for e in f.events)
    labels = {r.label for r in detect_recurring(scenario.transactions, TODAY)}
    assert {"Rent", "Payroll", "Social insurance & GHS contributions"} <= labels


def test_overdue_invoices_are_at_risk_until_chased(scenario):
    overdue = sum(i.amount_cents for i in scenario.invoices if i.status == "overdue")
    assert run(scenario).at_risk_cents == overdue


def test_categorise(scenario):
    by_desc = {t.description: categorise(t) for t in scenario.transactions}
    assert by_desc["JCC card settlement"] == "card_sales"
    assert by_desc["Payroll, 6 employees"] == "payroll"


def test_forecast_endpoint(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})
    body = client.get("/forecast").json()
    s = body["summary"]
    assert s["today"] == "2026-11-27"
    assert s["gap_cents"] == s["baseline_gap_cents"] > 0
    assert len(body["points"]) == 90
    assert all(e["category"] not in ("card_sales", "cash_deposit") for e in body["events"])


def test_the_bakery_is_profitable(scenario):
    """About EUR 23k a year before owner drawings on about EUR 300k of sales (~8%)."""
    start = TODAY - timedelta(days=182)
    by_cat: dict[str, int] = {}
    for t in scenario.transactions:
        if t.account_id == CURRENT and start <= t.posting_date < TODAY:
            by_cat[categorise(t)] = by_cat.get(categorise(t), 0) + t.amount_cents
    sales = sum(by_cat.get(c, 0) for c in ("card_sales", "cash_deposit", "customer_receipt"))
    vat = -by_cat["vat"]
    running = -sum(v for c, v in by_cat.items() if v < 0 and c not in ("vat", "drawings"))
    profit = sales - vat - running
    assert 28_000_000 <= 2 * sales <= 32_000_000
    assert 2_000_000 <= 2 * profit <= 2_500_000
    assert 0.07 <= profit / (sales - vat) <= 0.09
    assert profit > -by_cat["drawings"]  # the owner draws less than the business makes


def test_most_customers_pay_on_time(scenario):
    delays = customer_delays(scenario.invoices)
    late = {c for c, d in delays.items() if d > 14}
    assert late == {"CUS-HOTEL", "CUS-CAFE"}
    on_time = [c for c, d in delays.items() if d == 0]
    assert len(on_time) > len(delays) / 2
    paid = [i for i in scenario.invoices if i.status == "paid"]
    assert sum(i.paid_date <= i.due_date for i in paid) > len(paid) / 2


def test_cash_grows_over_the_year_apart_from_february(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})
    points = client.get("/financing/growth/path").json()["points"]
    start, end = points[0]["as_is_cents"], points[-1]["as_is_cents"]
    assert end > start + 300_000
    negative = [p["date"] for p in points if p["as_is_cents"] < 0]
    assert negative and all(d.startswith("2027-02") for d in negative)


def test_smart_nicosia_signal():
    sigs = signals_for("bakery", "Nicosia", TODAY, TODAY + timedelta(days=90))
    xmas = next(x for x in sigs if x.id == "xmas-market-2026")
    assert xmas.uplift == 0.18  # the CONCEPT.md example: +18% expected sales
    assert signals_for("bakery", "Limassol", TODAY, TODAY + timedelta(days=90)) == []
    assert signals_for("accounting", "Nicosia", TODAY, TODAY + timedelta(days=90)) == []


def test_signal_raises_december_revenue(scenario):
    plain = build_forecast(
        today=TODAY,
        opening_balance_cents=scenario.balances[CURRENT].current_cents,
        history=[t for t in scenario.transactions if t.account_id == CURRENT],
        invoices=scenario.invoices,
        bills=scenario.bills,
        vat_calendar=load_data("vat_calendar.json")["periods"],
    )
    assert run(scenario).lowest_balance_cents > plain.lowest_balance_cents
