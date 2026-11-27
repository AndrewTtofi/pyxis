"""Financing page: situation, the offer with its schedule, options and the lender's view."""

from datetime import date

from app.routers.financing import add_months, schedule


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def approve_actions(client):
    for p in client.post("/agents/run").json():
        assert client.post(f"/proposals/{p['id']}/approve").status_code == 200


def offer_of(client):
    return next(p for p in client.get("/proposals").json() if p["kind"] == "financing.offer")


def test_needs_a_bank_connection(client):
    assert client.get("/financing").status_code == 409


def test_annuity_schedule_ends_at_zero():
    rows = schedule(1_000_000, 0.069, 12, date(2027, 2, 7))
    assert len(rows) == 12
    assert rows[-1].balance_cents == 0
    assert sum(r.principal_cents for r in rows) == 1_000_000
    assert rows[0].date == date(2027, 3, 7)
    # Equal payments (bar rounding on the last), interest falling month by month
    assert {r.payment_cents for r in rows[:-1]} == {rows[0].payment_cents}
    assert abs(rows[-1].payment_cents - rows[0].payment_cents) <= 12
    assert rows[0].interest_cents > rows[-1].interest_cents
    # €10,000 at 6.9% over a year costs about €370 in interest
    assert 36_000 < sum(r.interest_cents for r in rows) < 38_000
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)


def test_before_the_plan_no_offer_and_options_sized_to_the_gap(client):
    connect(client)
    client.post("/agents/run")
    data = client.get("/financing").json()
    s = data["situation"]
    gap = client.get("/forecast").json()["summary"]["gap_cents"]
    assert s["gap_cents"] == gap > 0
    assert s["closed_by_plan_cents"] == 0
    assert s["pending_actions"] >= 2
    assert 0 < s["gap_if_pending_approved_cents"] < gap
    assert data["offer"] is None
    options = {o["id"]: o for o in data["options"]}
    assert set(options) == {"loan", "overdraft", "invoice"}
    assert options["loan"]["amount_cents"] >= gap and options["loan"]["amount_cents"] % 50_000 == 0
    assert options["overdraft"]["days_used"] > 0 and options["overdraft"]["cost_cents"] > 0
    assert options["invoice"]["invoice_count"] == 2
    assert options["invoice"]["amount_cents"] < options["invoice"]["invoice_total_cents"]
    lender = data["lender"]
    assert len(lender["months"]) >= 4 and lender["avg_monthly_card_cents"] > 0
    assert 0 < lender["lowest_month_share"] <= 1
    assert lender["overdue_count"] == 2


def test_offer_then_applied_facility(client):
    connect(client)
    approve_actions(client)
    client.post("/agents/run")
    data = client.get("/financing").json()
    s, offer = data["situation"], data["offer"]
    assert s["closed_by_plan_cents"] > 0 and s["gap_cents"] > 0
    assert offer["status"] == "proposed"
    assert offer["amount_cents"] == offer_of(client)["payload"]["amount_cents"]
    assert offer["lowest_without_cents"] < 0 <= offer["lowest_with_cents"]
    assert len(offer["schedule"]) == 12 and offer["schedule"][-1]["balance_cents"] == 0
    assert offer["total_repayable_cents"] == offer["amount_cents"] + offer["total_interest_cents"]
    assert len(offer["path"]) == 90
    options = {o["id"]: o for o in data["options"]}
    assert options["loan"]["cost_cents"] == offer["total_interest_cents"]
    # The chased invoices are already counted, so financing them can't close the gap
    assert options["invoice"]["chased_count"] == 2 and not options["invoice"]["covers_gap"]

    client.post(f"/proposals/{offer['proposal_id']}/approve")
    after = client.get("/financing").json()
    # The gap "before financing" stays visible; the facility is now active
    assert after["situation"]["gap_cents"] == s["gap_cents"]
    facility = after["offer"]
    assert facility["status"] == "executed"
    assert facility["application_ref"].startswith("BOC-WCL-")
    assert facility["next_repayment"]["n"] == 1
    assert facility["outstanding_cents"] == facility["amount_cents"]
    assert client.get("/forecast").json()["summary"]["gap_cents"] == 0
