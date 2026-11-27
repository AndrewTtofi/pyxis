"""B2, B3, B4, B5, B7 and J1 (docs/ideas.md) on demo data: suggestions, the tap, the bank call,
the audit trail, and the demo story's numbers staying the same until a tap."""

from datetime import date

import pytest

from app import funds
from app.forecast.engine import Forecast
from app.integrations import factory
from app.integrations.bank.base import FundsCheck
from app.integrations.bank.mock import MockBankClient


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def summary(client):
    return client.get("/forecast").json()["summary"]


def audit_actions(client):
    return [e["action"] for e in client.get("/audit").json()]


def suggestions(client):
    res = client.get("/banking/suggestions")
    assert res.status_code == 200, res.text
    return res.json()


# --- J1: the school's invoice through Jinius e-invoicing ----------------------------------
def test_school_is_a_public_customer_with_an_einvoice_suggestion(client):
    connect(client)
    s = suggestions(client)
    assert len(s["einvoice"]) == 1
    j1 = s["einvoice"][0]
    assert j1["payload"]["customer"] == "Strovolos Primary Canteen"
    assert j1["payload"]["customer_type"] == "public"
    assert j1["payload"]["days_sooner"] > 0
    assert "20 days" in j1["rationale"] and "20 μέρες" in j1["rationale_el"]
    assert j1["agent"] == "collections" and j1["kind"] == "collections.einvoice"


def test_einvoice_is_not_in_the_dashboard_plan(client):
    connect(client)
    kinds = {p["kind"] for p in client.post("/agents/run").json()}
    assert "collections.einvoice" not in kinds
    assert not any(k.startswith("payments.payroll") or k == "payments.utility" for k in kinds)


def test_demo_numbers_unchanged_until_the_einvoice_is_approved(client):
    connect(client)
    before = summary(client)
    suggestions(client)  # reading suggestions changes nothing
    client.post("/agents/run")
    assert summary(client) == before
    j1 = suggestions(client)["einvoice"][0]
    inv = j1["payload"]["invoice_id"]
    expected_before = next(
        i for i in client.get("/ledger").json()["receivables"]["items"] if i["invoice_id"] == inv
    )["expected_date"]

    res = client.post(j1["path"])
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "executed"
    assert res.json()["result"]["channel"] == "jinius_einvoice"

    item = next(
        i for i in client.get("/ledger").json()["receivables"]["items"] if i["invoice_id"] == inv
    )
    assert item["expected_date"] == j1["payload"]["einvoice_date"] < expected_before
    acts = audit_actions(client)
    assert "proposal.created" in acts and "proposal.approved" in acts
    assert "collections.einvoice.executed" in acts
    assert suggestions(client)["einvoice"] == []  # done once
    assert client.post(j1["path"]).status_code == 404


def test_einvoice_does_not_hold_back_the_financing_offer(client):
    connect(client)
    for p in client.post("/agents/run").json():
        client.post(f"/proposals/{p['id']}/approve")
    kinds = {p["kind"] for p in client.get("/proposals").json()}
    assert "financing.offer" in kinds


# --- B2: electricity and water bills -------------------------------------------------------
def test_utility_bill_is_paid_through_the_bank_on_its_due_date(client):
    connect(client)
    before = summary(client)
    bills = suggestions(client)["utilities"]
    names = {b["biller_name"] for b in bills}
    assert {"Electricity Authority", "Nicosia Water Board"} <= names
    eac = next(b for b in bills if b["biller_code"] == "19")
    assert eac["status"] == "due"
    res = client.post(eac["path"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["kind"] == "payments.utility" and body["status"] == "executed"
    assert body["result"]["funds_check"]["bank"]["available"] is True
    paid = next(b for b in suggestions(client)["utilities"] if b["bill_id"] == eac["bill_id"])
    assert paid["status"] == "paid"
    assert summary(client) == before  # paid on the due date: the forecast is unchanged
    assert client.post(eac["path"]).status_code == 404  # never paid twice


def test_billers_come_from_the_bank(client):
    connect(client)
    billers = {b["code"]: b["name"] for b in client.get("/banking/billers").json()}
    assert billers["19"] == "Electricity Authority" and billers["17"] == "Nicosia Water Board"


# --- B4: payroll as one group payment ------------------------------------------------------
def test_payroll_suggestions_and_payment(client):
    connect(client)
    before = summary(client)
    payroll = suggestions(client)["payroll"]
    assert payroll, "the next payroll is within 31 days"
    p = payroll[0]
    lines = p["payload"]["lines"]
    assert len(lines) == 6
    assert sum(x["amount_cents"] for x in lines) == p["payload"]["total_cents"]
    res = client.post(p["path"])
    assert res.status_code == 200, res.text
    assert res.json()["result"]["raw_status"] == "CPLT"
    assert summary(client) == before


def test_thirteenth_salary_is_suggested(client):
    connect(client)
    kinds = {x["payload"]["kind"] for x in suggestions(client)["payroll"]}
    assert "13th" in kinds


# --- B5: hold the supplier batch -----------------------------------------------------------
def test_hold_batch_cancels_and_reproposes(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    batch = next(p for p in proposals if p["kind"] == "payments.batch")
    assert suggestions(client)["holds"] == []  # nothing pending at the bank yet
    assert client.post(f"/proposals/{batch['id']}/approve").json()["status"] == "executed"

    holds = suggestions(client)["holds"]
    assert len(holds) == 1
    hold = holds[0]
    res = client.post(hold["path"])
    assert res.status_code == 200, res.text
    result = res.json()["result"]
    again = next(p for p in client.get("/proposals").json() if p["id"] == result["reproposed_id"])
    assert again["kind"] == "payments.batch" and again["status"] == "proposed"
    assert again["payload"]["held_from"] == batch["id"]
    # The bills are no longer "scheduled": they wait for the new batch
    bills = {b["bill_id"]: b for b in client.get("/ledger").json()["payables"]["items"]}
    held_ids = [x["bill_id"] for x in batch["payload"]["payments"]]
    assert all(bills[i]["state"] != "scheduled" for i in held_ids)
    assert result["cancelled_batch_id"] in factory._bank_for("demo").cancelled
    assert "payments.hold_batch.executed" in audit_actions(client)
    # Approving the new batch pays the bills later
    res = client.post(f"/proposals/{again['id']}/approve")
    assert res.json()["status"] == "executed", res.text


# --- B3: funds check -----------------------------------------------------------------------
def test_funds_check_endpoint(client):
    connect(client)
    ok = client.post("/banking/funds-check", json={"amount_cents": 100_000}).json()
    assert ok["available"] is True and ok["source"] == "balance"
    too_much = client.post("/banking/funds-check", json={"amount_cents": 5_000_000}).json()
    assert too_much["available"] is False
    assert "€50,000" in too_much["message"] and "50.000 €" in too_much["message_el"]


def test_funds_check_blocks_a_payment_the_account_cant_cover(client, monkeypatch):
    connect(client)
    proposals = client.post("/agents/run").json()
    batch = next(p for p in proposals if p["kind"] == "payments.batch")

    async def no(self, subscription_id, account_id, amount_cents):
        return FundsCheck(
            account_id=account_id, amount_cents=amount_cents, available=False, source="bank"
        )

    monkeypatch.setattr(MockBankClient, "check_funds", no)
    res = client.post(f"/proposals/{batch['id']}/approve")
    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "insufficient_funds"
    assert "Not sent" in body["detail"] and "Δεν στάλθηκε" in body["detail_el"]
    again = next(p for p in client.get("/proposals").json() if p["id"] == batch["id"])
    assert again["status"] == "proposed"  # nothing went to the bank; it can be approved later
    assert "proposal.blocked" in audit_actions(client)


def test_forecast_check_finds_the_first_short_day():
    points = [
        {"date": date(2026, 12, d), "balance_cents": b}
        for d, b in ((1, 50_000), (2, 30_000), (3, 10_000), (4, 40_000))
    ]
    fc = Forecast(
        start=date(2026, 12, 1),
        opening_balance_cents=50_000,
        points=points,
        events=[],
        lowest_balance_cents=10_000,
        lowest_date=date(2026, 12, 3),
        first_negative_date=None,
        vat=None,
        at_risk_cents=0,
    )
    assert funds.forecast_check(fc, [funds.Payment(5_000, date(2026, 12, 2))]) is None
    short = funds.forecast_check(fc, [funds.Payment(20_000, date(2026, 12, 2))])
    assert short == {"date": "2026-12-03", "balance_cents": -10_000}
    # Already counted in the forecast: not counted twice
    assert funds.forecast_check(fc, [funds.Payment(20_000, date(2026, 12, 2), True)]) is None


# --- B7: loans -----------------------------------------------------------------------------
def test_demo_has_no_existing_loans(client):
    connect(client)
    assert client.get("/banking/loans").json() == []


@pytest.mark.parametrize("path", ["/banking/suggestions", "/banking/loans", "/banking/billers"])
def test_banking_needs_a_connection(client, path):
    assert client.get(path).status_code == 409


# --- B1 and B2 on the personal side ---------------------------------------------------------
def test_goal_standing_order(client):
    connect(client)
    goal = client.get("/personal/savings").json()["goals"][0]
    assert goal["standing_order"] is None
    amount = goal["monthly_needed_cents"]
    res = client.post(f"/personal/goals/{goal['id']}/standing-order", json={"amount_cents": amount})
    assert res.status_code == 200, res.text
    so = res.json()["standing_order"]
    assert so["amount_cents"] == amount and so["frequency"] == "MONTHLY"
    assert so["start_date"] == "2026-12-01" and so["bank_status"] == "ACTV"
    again = client.post(
        f"/personal/goals/{goal['id']}/standing-order", json={"amount_cents": amount}
    )
    assert again.status_code == 409
    acts = audit_actions(client)
    assert "personal.standing_order.proposed" in acts and "personal.standing_order.created" in acts


def test_standing_order_needs_the_money_for_the_first_transfer(client):
    connect(client)
    goal = client.get("/personal/savings").json()["goals"][0]
    res = client.post(
        f"/personal/goals/{goal['id']}/standing-order", json={"amount_cents": 1_000_000}
    )
    assert res.status_code == 409
    assert res.json()["code"] == "insufficient_funds" and res.json()["detail_el"]


def test_household_bills_are_paid_once(client):
    connect(client)
    bills = client.get("/personal/bills").json()
    assert bills and {b["biller_code"] for b in bills} <= {"18", "19", "21"}
    b = bills[0]
    res = client.post(f"/personal/bills/{b['bill_id']}/pay")
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "paid"
    assert client.post(f"/personal/bills/{b['bill_id']}/pay").status_code == 409
    assert "personal.bill.paid" in audit_actions(client)


# --- The assistant -----------------------------------------------------------------------------
def ask(client, text, workspace="business", lang="en"):
    res = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": text}],
            "workspace": workspace,
            "lang": lang,
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_assistant_einvoice_answer_and_action(client):
    connect(client)
    a = ask(client, "How can I get paid faster by the school?")
    assert "Jinius" in a["reply"] and "20 days" in a["reply"]
    paths = [x.get("path") for x in a["actions"]]
    assert any(p and p.startswith("/banking/einvoice/") for p in paths)
    el = ask(client, "Πώς θα πληρωθώ πιο γρήγορα από το σχολείο;", lang="el")
    assert "Jinius" in el["reply"] and "20 μέρες" in el["reply"]


def test_assistant_who_owes_mentions_jinius(client):
    connect(client)
    a = ask(client, "Who owes me money?")
    assert "Jinius e-invoices within 20 days" in a["reply"]


def test_assistant_utility_payroll_and_household(client):
    connect(client)
    a = ask(client, "Pay the electricity bill")
    assert any((x.get("path") or "").startswith("/banking/utilities/") for x in a["actions"])
    p = ask(client, "Pay the 13th salary")
    assert any((x.get("path") or "").startswith("/banking/payroll/") for x in p["actions"])
    h = ask(client, "Pay my phone bill", workspace="personal")
    assert any((x.get("path") or "").startswith("/personal/bills/") for x in h["actions"])


def test_assistant_goals_offer_a_standing_order(client):
    connect(client)
    a = ask(client, "How are my goals?", workspace="personal")
    action = next(x for x in a["actions"] if (x.get("path") or "").endswith("/standing-order"))
    assert action["body"]["amount_cents"] > 0
    res = client.post(action["path"], json=action["body"])
    assert res.status_code == 200, res.text
