"""Cash flow page: the plan agrees with /forecast, and owner what-ifs change it everywhere."""

from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def cashflow(client):
    r = client.get("/cashflow")
    assert r.status_code == 200, r.text
    return r.json()


def lowest(client):
    return client.get("/forecast").json()["summary"]["lowest_balance_cents"]


def test_needs_a_bank_connection(client):
    assert client.get("/cashflow").status_code == 409


def test_summary_weeks_and_events_agree_with_the_forecast(client):
    connect(client)
    data = cashflow(client)
    fc = client.get("/forecast").json()
    s, fs = data["summary"], fc["summary"]
    assert s["opening_balance_cents"] == fs["opening_balance_cents"]
    assert s["lowest_balance_cents"] == fs["lowest_balance_cents"]
    assert s["lowest_date"] == fs["lowest_date"]
    assert s["gap_cents"] == fs["gap_cents"] > 0
    assert s["closing_balance_cents"] == fc["points"][-1]["balance_cents"]
    assert (
        s["opening_balance_cents"] + s["total_in_cents"] + s["total_out_cents"]
        == (s["closing_balance_cents"])
    )

    weeks = data["weeks"]
    assert weeks[0]["start"] == s["today"] and weeks[-1]["end"] == s["horizon_end"]
    assert sum(w["in_cents"] for w in weeks) == s["total_in_cents"]
    assert weeks[-1]["closing_cents"] == s["closing_balance_cents"]
    short = [w for w in weeks if w["short"]]
    assert short and all(w["start"] >= "2027-02-01" for w in short)  # the February gap

    events = data["events"]
    assert sum(e["amount_cents"] for e in events) == s["total_in_cents"] + s["total_out_cents"]
    origins = {e["origin"] for e in events}
    assert {"sales_model", "recurring", "invoice", "bill", "vat", "rule"} <= origins
    # Card sales are grouped per week, not one line per day
    assert len([e for e in events if e["category"] == "card_sales"]) == len(weeks)


def test_one_off_expense_moves_the_forecast_everywhere_and_can_be_removed(client):
    connect(client)
    before = lowest(client)
    r = client.post(
        "/cashflow/what-ifs",
        json={
            "kind": "one_off",
            "on_date": "2026-12-15",
            "amount_cents": -450_000,
            "label": "New deck oven",
            "note": "Quote from Kition",
        },
    )
    assert r.status_code == 201, r.text
    wid = r.json()["id"]
    assert r.json()["source"] == "user" and r.json()["removable"]

    assert lowest(client) == before - 450_000  # the overview uses it too
    data = cashflow(client)
    assert data["summary"]["what_if_count"] == 1
    assert data["summary"]["lowest_without_what_ifs_cents"] == before
    oven = next(e for e in data["events"] if e["label"] == "New deck oven")
    assert oven["origin"] == "what_if" and oven["changed_by"] == "what_if"
    assert oven["adjustment_id"] == wid and oven["amount_cents"] == -450_000

    assert client.delete(f"/cashflow/what-ifs/{wid}").status_code == 200
    assert lowest(client) == before
    assert client.delete(f"/cashflow/what-ifs/{wid}").status_code == 404

    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
        actions = [a for a in rows if a.action.startswith("cash")]
    assert [a.action for a in actions] == ["cashflow.what_if.added", "cashflow.what_if.removed"]
    assert "New deck oven" in actions[0].summary and "€4,500" in actions[0].summary
    assert "4.500 €" in actions[0].details["summary_el"]


def test_invoice_paid_on_a_date(client):
    connect(client)
    data = cashflow(client)
    inv = next(i for i in data["invoices"] if i["status"] == "open" and i["expected_date"])
    r = client.post(
        "/cashflow/what-ifs",
        json={"kind": "collection", "ref_id": inv["id"], "on_date": "2026-12-01"},
    )
    assert r.status_code == 201, r.text
    after = cashflow(client)
    moved = next(e for e in after["events"] if e["origin"] == "invoice" and inv["id"] in e["id"])
    assert moved["date"] == "2026-12-01" and moved["changed_by"] == "what_if"

    # A second what-if for the same invoice replaces the first
    client.post(
        "/cashflow/what-ifs",
        json={"kind": "collection", "ref_id": inv["id"], "on_date": "2026-12-02"},
    )
    user = [a for a in cashflow(client)["adjustments"] if a["source"] == "user"]
    assert len(user) == 1 and user[0]["on_date"] == "2026-12-02"


def test_overdue_invoice_what_if_clears_the_at_risk_amount(client):
    connect(client)
    data = cashflow(client)
    assert data["summary"]["at_risk_cents"] > 0
    overdue = [i for i in data["invoices"] if i["status"] == "overdue"]
    for inv in overdue:
        client.post(
            "/cashflow/what-ifs",
            json={"kind": "collection", "ref_id": inv["id"], "on_date": "2026-12-20"},
        )
    after = cashflow(client)
    assert after["summary"]["at_risk_cents"] == 0
    labels = [e["label"] for e in after["events"] if e["changed_by"] == "what_if"]
    assert labels and not any("chased" in label for label in labels)


def test_move_a_bill(client):
    connect(client)
    data = cashflow(client)
    bill = next(b for b in data["bills"] if b["id"] == "BILL-0201")
    before = data["summary"]["lowest_balance_cents"]
    r = client.post(
        "/cashflow/what-ifs",
        json={"kind": "bill_date", "ref_id": bill["id"], "on_date": "2027-02-22"},
    )
    assert r.status_code == 201, r.text
    after = cashflow(client)
    assert after["summary"]["lowest_balance_cents"] > before
    assert next(b for b in after["bills"] if b["id"] == "BILL-0201")["planned_date"] == "2027-02-22"


def test_validation(client):
    connect(client)
    post = lambda body: client.post("/cashflow/what-ifs", json=body).status_code  # noqa: E731
    one_off = {"kind": "one_off", "on_date": "2026-12-15", "amount_cents": 100, "label": "x"}
    assert post({**one_off, "amount_cents": 0}) == 422
    assert post({**one_off, "label": "  "}) == 422
    assert post({**one_off, "on_date": "2026-11-01"}) == 422  # in the past
    assert post({**one_off, "on_date": "2027-06-01"}) == 422  # beyond the 90 days
    assert post({"kind": "collection", "on_date": "2026-12-15"}) == 422
    assert post({"kind": "collection", "ref_id": "NOPE", "on_date": "2026-12-15"}) == 422
    assert post({"kind": "bill_date", "ref_id": "NOPE", "on_date": "2026-12-15"}) == 422
    assert post({"kind": "revenue_uplift", "on_date": "2026-12-15"}) == 422


def test_agent_plan_rows_are_read_only(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    reschedule = next(p for p in proposals if p["kind"] == "payments.reschedule")
    assert client.post(f"/proposals/{reschedule['id']}/approve").status_code == 200
    data = cashflow(client)
    agent = [a for a in data["adjustments"] if a["source"] == "agent"]
    assert agent and not any(a["removable"] for a in agent)
    assert any(e["changed_by"] == "plan" for e in data["events"])
    assert client.delete(f"/cashflow/what-ifs/{agent[0]['id']}").status_code == 403
