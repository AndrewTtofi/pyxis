"""Invoices & bills page: Jinius data overlaid with Tameio's plan state."""

from datetime import date


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def by_kind(proposals):
    return {p["kind"]: p for p in proposals}


def ledger(client):
    res = client.get("/ledger")
    assert res.status_code == 200, res.text
    return res.json()


def test_ledger_works_without_a_bank_connection(client):
    data = ledger(client)
    assert data["source"] == "demo"
    rec, pay = data["receivables"], data["payables"]
    assert rec["count"] == 6 and pay["count"] == 5
    # Totals add up and ageing buckets cover everything
    assert rec["total_cents"] == sum(i["amount_cents"] for i in rec["items"])
    assert sum(b["amount_cents"] for b in rec["ageing"]) == rec["total_cents"]
    assert sum(b["amount_cents"] for b in pay["ageing"]) == pay["total_cents"]
    assert [b["key"] for b in rec["ageing"]] == ["not_due", "d1_30", "d31_60", "d60_plus"]
    assert data["sales"]["count"] > 0 and data["sales"]["total_cents"] > 0


def test_two_overdue_invoices_come_first_and_are_at_risk(client):
    rec = ledger(client)["receivables"]
    first, second = rec["items"][:2]
    assert {first["customer_name"], second["customer_name"]} == {
        "Ledra Avenue Hotel",
        "Plátanos Café",
    }
    assert first["days_overdue"] > second["days_overdue"] > 0
    assert all(i["state"] == "overdue" for i in (first, second))
    # Without a reminder the forecast does not count on them
    assert first["expected_date"] is None
    assert rec["at_risk_cents"] == rec["overdue_cents"] == 318_000 + 146_500
    # Open invoices get an expected date from the customer's usual delay
    open_items = [i for i in rec["items"] if i["state"] == "open"]
    assert open_items and all(i["expected_date"] >= i["due_date"] for i in open_items)


def test_usual_payment_delay_matches_the_forecast_engine(client):
    from app.forecast.engine import customer_delays
    from app.integrations.jinius.mock import MockJiniusClient

    customers = {c["customer_id"]: c for c in ledger(client)["receivables"]["customers"]}
    hotel = customers["CUS-HOTEL"]
    delays = customer_delays(MockJiniusClient(today=date(2026, 11, 27))._scenario.invoices)
    assert hotel["usual_delay_days"] == delays["CUS-HOTEL"] > 25
    assert customers["CUS-OFFICE"]["usual_delay_days"] < 10
    assert 0 < len(hotel["history"]) <= 6
    assert hotel["paid_count"] >= len(hotel["history"])
    assert hotel["open_cents"] > 0


def test_pending_proposals_are_linked_to_their_items(client):
    connect(client)
    proposals = by_kind(client.post("/agents/run").json())
    data = ledger(client)
    overdue = [i for i in data["receivables"]["items"] if i["state"] == "overdue"]
    assert len(overdue) == 2
    assert all(i["pending_proposal"]["kind"] == "collections.reminder" for i in overdue)

    bills = {b["bill_id"]: b for b in data["payables"]["items"]}
    reschedule = proposals["payments.reschedule"]
    assert bills[reschedule["payload"]["bill_id"]]["pending_proposal"]["id"] == reschedule["id"]
    batch = proposals["payments.batch"]
    for p in batch["payload"]["payments"]:
        assert bills[p["bill_id"]]["pending_proposal"]["kind"] == "payments.batch"


def test_status_follows_the_approved_plan(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    for p in proposals:
        if p["agent"] in ("collections", "payments"):
            assert client.post(f"/proposals/{p['id']}/approve").json()["status"] == "executed"
    kinds = by_kind(proposals)
    data = ledger(client)

    rec = data["receivables"]
    chased = [i for i in rec["items"] if i["state"] == "reminder_sent"]
    assert len(chased) == 2
    assert all(i["expected_date"] and i["reminder_sent_on"] for i in chased)
    assert all(i["pending_proposal"] is None for i in rec["items"])
    assert rec["at_risk_cents"] == 0

    bills = {b["bill_id"]: b for b in data["payables"]["items"]}
    moved = bills[kinds["payments.reschedule"]["payload"]["bill_id"]]
    assert moved["state"] == "moved"
    assert moved["pay_date"] == kinds["payments.reschedule"]["payload"]["to_date"]
    assert moved["pay_date"] > moved["due_date"]
    batch_ids = {p["bill_id"] for p in kinds["payments.batch"]["payload"]["payments"]}
    assert all(bills[i]["state"] == "scheduled" for i in batch_ids)
    assert data["payables"]["scheduled_cents"] == sum(bills[i]["amount_cents"] for i in batch_ids)
    assert all(b["pending_proposal"] is None for b in bills.values())


def test_user_what_if_collection_shows_as_expected(client):
    from app.db import SessionLocal
    from app.models import PlanAdjustment

    with SessionLocal() as db:
        db.add(
            PlanAdjustment(
                kind="collection",
                ref_id="INV-0023",
                on_date=date(2026, 12, 20),
                amount_cents=318_000,
                source="user",
            )
        )
        db.commit()
    item = next(i for i in ledger(client)["receivables"]["items"] if i["invoice_id"] == "INV-0023")
    assert item["state"] == "expected"
    assert item["expected_date"] == "2026-12-20"
    assert item["reminder_sent_on"] is None
