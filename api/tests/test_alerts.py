"""Alerts centre and the cash safety buffer, computed from the forecast, plan and profile."""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select

from app.db import SessionLocal
from app.models import BankConnection
from app.routers.alerts import _vat
from tests.test_agents import connect

PROFILE = {
    "name": "Maria's Bakery",
    "sector": "bakery",
    "city": "Nicosia",
    "language": "en",
    "cash_buffer_cents": 0,
    "alert_shortfall": True,
    "alert_overdue": True,
}


def set_profile(client, **changes):
    res = client.put("/profile", json={**PROFILE, **changes})
    assert res.status_code == 200, res.text


def alerts(client):
    res = client.get("/alerts")
    assert res.status_code == 200, res.text
    return res.json()["alerts"]


def kinds(items):
    return [a["kind"] for a in items]


def test_no_bank_connection_means_no_alerts(client):
    res = client.get("/alerts")
    assert res.status_code == 200
    assert res.json() == {"today": "2026-11-27", "alerts": []}


def test_demo_alerts_flag_the_gap_late_payers_and_this_weeks_bills(client):
    connect(client)
    items = alerts(client)
    summary = client.get("/forecast").json()["summary"]

    first = items[0]
    assert first["kind"] == "shortfall" and first["severity"] == "critical"
    assert first["date"] == summary["first_negative_date"]
    assert first["amount_cents"] == summary["gap_cents"] > 0
    assert "February" in first["title"] and "Φεβρουαρίου" in first["title_el"]
    assert first["href"] == "/cashflow#plan"

    overdue = [a for a in items if a["kind"] == "overdue"]
    assert len(overdue) == 2 and all(a["severity"] == "warning" for a in overdue)
    assert all("Not chased yet" in a["body"] for a in overdue)
    assert all(a["href"] == "/invoices" for a in overdue)

    bills = [a for a in items if a["kind"] == "bill"]
    assert bills and all("2026-11-27" <= a["date"] <= "2026-12-04" for a in bills)

    # VAT is due 10 February (more than 30 days away), consent is fresh, nothing is pending.
    assert not {"vat", "consent", "proposals", "buffer"} & set(kinds(items))
    # Most urgent first, then soonest first; every alert is bilingual and links somewhere.
    order = {"critical": 0, "warning": 1, "info": 2}
    keys = [(order[a["severity"]], a["date"]) for a in items]
    assert keys == sorted(keys)
    assert all(a["title_el"] and a["body_el"] and a["link_label_el"] for a in items)
    assert all(a["href"].startswith("/") for a in items)
    assert len({a["id"] for a in items}) == len(items)


def test_buffer_zero_leaves_the_forecast_as_it_was(client):
    connect(client)
    summary = client.get("/forecast").json()["summary"]
    assert summary["buffer_cents"] == 0 and summary["first_below_buffer_date"] is None


def test_buffer_warns_before_the_balance_goes_below_zero(client):
    connect(client)
    set_profile(client, cash_buffer_cents=300_000)
    forecast = client.get("/forecast").json()
    s = forecast["summary"]
    assert s["buffer_cents"] == 300_000
    below = s["first_below_buffer_date"]
    assert below is not None and below < s["first_negative_date"]
    # It really is the first day below the buffer.
    days = [p for p in forecast["points"] if p["date"] <= below]
    assert days[-1]["balance_cents"] < 300_000
    assert all(p["balance_cents"] >= 300_000 for p in days[:-1])

    buffer = next(a for a in alerts(client) if a["kind"] == "buffer")
    assert buffer["severity"] == "warning" and buffer["date"] == below
    assert "€3,000 safety buffer" in buffer["title"]
    assert "3.000 €" in buffer["title_el"]
    assert "before your account goes below zero" in buffer["body"]


def test_buffer_above_the_opening_balance_is_below_today(client):
    connect(client)
    set_profile(client, cash_buffer_cents=50_000_000)
    s = client.get("/forecast").json()["summary"]
    assert s["first_below_buffer_date"] == s["today"]
    buffer = next(a for a in alerts(client) if a["kind"] == "buffer")
    assert buffer["title"].startswith("Your cash is below your")


def test_alert_preferences_switch_off_shortfall_and_overdue_alerts(client):
    connect(client)
    set_profile(client, cash_buffer_cents=300_000, alert_shortfall=False, alert_overdue=False)
    found = set(kinds(alerts(client)))
    assert not {"shortfall", "buffer", "overdue"} & found
    assert "bill" in found  # deadlines still show
    # The forecast itself still reports the buffer: preferences only silence alerts.
    assert client.get("/forecast").json()["summary"]["first_below_buffer_date"] is not None


def test_alerts_follow_the_plan(client):
    connect(client)
    client.post("/agents/run")
    items = alerts(client)
    waiting = next(a for a in items if a["kind"] == "proposals")
    pending = [p for p in client.get("/proposals").json() if p["status"] == "proposed"]
    assert waiting["severity"] == "info" and waiting["href"] == "/agents"
    assert waiting["title"] == f"{len(pending)} decisions are waiting for you"
    overdue = [a for a in items if a["kind"] == "overdue"]
    assert all("ready for your approval" in a["body"] for a in overdue)

    for p in pending:
        assert client.post(f"/proposals/{p['id']}/approve").status_code == 200
    items = alerts(client)
    # The financing offer is now the one decision left.
    assert "1 decision is waiting for you" in [a["title"] for a in items]
    assert "shortfall" in kinds(items)  # the plan shrinks the gap but does not close it

    offer = next(p for p in client.get("/proposals").json() if p["status"] == "proposed")
    assert client.post(f"/proposals/{offer['id']}/approve").status_code == 200
    items = alerts(client)
    assert not {"shortfall", "proposals"} & set(kinds(items))
    chased = [a for a in items if a["kind"] == "overdue"]
    assert chased and all(a["severity"] == "info" for a in chased)
    assert all("Reminder sent" in a["body"] for a in chased)
    # Bills sent to the bank in the payment run no longer need attention.
    assert all(a["kind"] != "bill" or "BILL-0101" not in a["id"] for a in items)


def test_bank_consent_expiring_within_30_days(client):
    connect(client)
    assert "consent" not in kinds(alerts(client))
    with SessionLocal() as db:
        conn = db.scalars(select(BankConnection)).one()
        conn.created_at = datetime.now(UTC) - timedelta(days=165)
        db.commit()
    consent = next(a for a in alerts(client) if a["kind"] == "consent")
    assert consent["severity"] == "warning" and consent["href"] == "/settings"
    assert "14 days left" in consent["body"] or "15 days left" in consent["body"]
    expected = (datetime.now(UTC) + timedelta(days=15)).date().isoformat()
    assert consent["date"] == expected


def test_vat_alert_within_30_days_only():
    vat = {"period": "2026-Q4", "due": "2027-02-10", "amount_cents": 366_529}
    fc = SimpleNamespace(vat=vat)
    near = _vat(fc, date(2027, 1, 20))
    assert near is not None and near.severity == "warning" and near.date == date(2027, 2, 10)
    assert "Q4 2026" in near.title and "Δ΄ τριμήνου 2026" in near.title_el
    assert "21 days" in near.body
    assert _vat(fc, date(2026, 11, 27)) is None
    assert _vat(fc, date(2027, 2, 11)) is None
