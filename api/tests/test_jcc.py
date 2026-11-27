"""JCC card payments on the mock gateway: REST shapes, pay links in reminders, the callback,
the counter QR, refunds, the assistant, and that nothing changes until someone actually pays."""

import asyncio

import pytest

from app.db import SessionLocal
from app.integrations.jcc.base import JccError, OrderStatus
from app.integrations.jcc.mock import MockJccGateway
from app.integrations.jcc.test_gateway import JccTestGateway


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def run(coro):
    return asyncio.run(coro)


def hotel_link(client) -> tuple[dict, str]:
    """Run the agents; the hotel's reminder and the order id of its pay link."""
    proposals = client.post("/agents/run").json()
    rem = next(
        p
        for p in proposals
        if p["kind"] == "collections.reminder" and "Hotel" in p["payload"]["customer"]
    )
    link = rem["payload"]["pay_link"]
    return rem, link.split("/pay/")[1].split("?")[0]


# ---- Gateway shapes ---------------------------------------------------------------------
def test_mock_gateway_mirrors_the_rest_shapes():
    with SessionLocal() as db:
        gw = MockJccGateway(db, "http://web.test")
        reg = run(gw.register("INV-1", 12_345, description="Invoice INV-1", language="el"))
        assert reg.formUrl == f"http://web.test/pay/{reg.orderId}?lang=el"
        assert len(reg.orderId) == 36  # a UUID, like JCC's mdOrder

        st = run(gw.status(reg.orderId))
        assert st.errorCode == "0" and st.orderNumber == "INV-1"
        assert st.orderStatus == OrderStatus.REGISTERED == 0
        assert st.amount == 12_345 and st.currency == "978"
        assert st.paymentAmountInfo.paymentState == "CREATED"

        # orderNumber is unique per merchant, as on the real gateway (errorCode 1)
        with pytest.raises(JccError) as e:
            run(gw.register("INV-1", 100))
        assert e.value.error_code == "1"

        paid = run(gw.complete(reg.orderId, "apple_pay"))
        assert paid.orderStatus == OrderStatus.DEPOSITED == 2
        assert paid.paymentAmountInfo.depositedAmount == 12_345
        assert paid.cardAuthInfo and paid.cardAuthInfo.pan == "411111**1111"

        assert run(gw.refund(reg.orderId, 345)).errorCode == "0"
        assert run(gw.status(reg.orderId)).orderStatus == OrderStatus.DEPOSITED  # partial
        run(gw.refund(reg.orderId, 12_000))
        st = run(gw.status(reg.orderId))
        assert st.orderStatus == OrderStatus.REFUNDED == 4
        assert st.paymentAmountInfo.refundedAmount == 12_345
        with pytest.raises(JccError):
            run(gw.refund(reg.orderId, 1))  # nothing left

        other = run(gw.register("INV-2", 500))
        assert run(gw.decline(other.orderId)).orderStatus == OrderStatus.DECLINED == 6
        with pytest.raises(JccError):
            run(gw.complete(other.orderId, "card"))
        with pytest.raises(JccError):
            run(gw.status("00000000-0000-0000-0000-000000000000"))


def test_test_gateway_needs_credentials():
    gw = JccTestGateway("https://gateway-test.jcc.com.cy/payment/rest", "", "")
    with pytest.raises(JccError) as e:
        run(gw.register("INV-1", 100))
    assert "JCC_USERNAME" in e.value.error_message


# ---- Pay links in reminders ---------------------------------------------------------------
def test_reminders_carry_a_mock_pay_link_and_nothing_changes_before_payment(client):
    connect(client)
    before = client.get("/forecast").json()["summary"]

    rem, order_id = hotel_link(client)
    ledger_before = client.get("/ledger").json()["receivables"]
    link = rem["payload"]["pay_link"]
    assert link.startswith("http://localhost:3000/pay/")
    assert link in rem["payload"]["email"]["body"]

    page = client.get(f"/jcc/pay/{order_id}").json()
    assert page["merchant"] == "Maria's Bakery"
    assert page["invoice_number"] == rem["payload"]["invoice_number"]
    assert page["amount_cents"] == rem["payload"]["amount_cents"]
    assert page["status"] == "registered" and page["gateway"] == "mock"

    # Running the agents again reuses the same order (no duplicate pay links)
    client.post("/agents/run")
    assert len(client.get("/jcc/orders").json()["orders"]) == len(
        [p for p in client.get("/proposals").json() if p["kind"] == "collections.reminder"]
    )

    # Registered but unpaid orders leave every number alone
    assert client.get("/ledger").json()["receivables"] == ledger_before
    after_run = client.get("/forecast").json()["summary"]
    assert after_run["opening_balance_cents"] == before["opening_balance_cents"]
    assert not any(a["kind"] == "payment" for a in client.get("/alerts").json()["alerts"])


def test_paying_marks_the_invoice_paid_adds_the_cash_audits_and_alerts(client):
    connect(client)
    rem, order_id = hotel_link(client)
    amount = rem["payload"]["amount_cents"]
    number = rem["payload"]["invoice_number"]
    before = client.get("/forecast").json()["summary"]

    res = client.post(f"/jcc/mock/pay/{order_id}", json={"method": "apple_pay"})
    assert res.status_code == 200
    assert res.json()["status"] == "paid" and res.json()["method"] == "apple_pay"

    # The invoice is paid everywhere: gone from receivables, in the customer's history
    rec = client.get("/ledger").json()["receivables"]
    assert number not in [i["number"] for i in rec["items"]]
    hotel = next(c for c in rec["customers"] if "Hotel" in c["name"])
    assert hotel["history"][0]["number"] == number

    # The forecast receives the cash today
    after = client.get("/forecast").json()["summary"]
    assert after["opening_balance_cents"] == before["opening_balance_cents"] + amount
    assert after["lowest_balance_cents"] > before["lowest_balance_cents"]

    # Audit: the customer paid
    entries = client.get("/audit").json()
    entries = entries if isinstance(entries, list) else entries.get("entries", [])
    paid = [e for e in entries if e["action"] == "jcc.paid"]
    assert len(paid) == 1 and paid[0]["actor"] == "customer"
    assert paid[0]["details"]["order_id"] == order_id

    # An alert tells the owner
    alerts = [a for a in client.get("/alerts").json()["alerts"] if a["kind"] == "payment"]
    assert len(alerts) == 1 and number in alerts[0]["title"]

    # A repeated callback changes nothing and writes no second audit entry
    assert client.get("/jcc/callback", params={"mdOrder": order_id}).json() == {"status": "paid"}
    entries = client.get("/audit").json()
    entries = entries if isinstance(entries, list) else entries.get("entries", [])
    assert len([e for e in entries if e["action"] == "jcc.paid"]) == 1

    # Paying twice is refused
    assert client.post(f"/jcc/mock/pay/{order_id}", json={"method": "card"}).status_code == 409

    # The reset forgets it all
    client.post("/demo/reset")
    connect(client)
    assert client.get("/forecast").json()["summary"] == before


def test_a_forged_callback_cannot_mark_anything_paid(client):
    connect(client)
    _, order_id = hotel_link(client)
    res = client.get(
        "/jcc/callback", params={"mdOrder": order_id, "operation": "deposited", "status": 1}
    )
    assert res.json() == {"status": "registered"}
    assert client.get("/jcc/callback", params={"mdOrder": "nope"}).status_code == 404


def test_decline_and_refund(client):
    connect(client)
    _, order_id = hotel_link(client)
    declined = client.post(f"/jcc/mock/decline/{order_id}", json={}).json()
    assert declined["status"] == "declined"
    # The next agents run gives the invoice a fresh order with a new orderNumber
    run_again = client.post("/agents/run").json()
    assert run_again  # still listed
    orders = client.get("/jcc/orders").json()["orders"]
    assert all(o["status"] in ("registered", "declined") for o in orders)

    # Refund a counter payment
    link = client.get("/jcc/counter").json()["link_id"]
    paid = client.post(f"/jcc/mock/pay/{link}", json={"method": "card", "amount_cents": 4_250})
    assert paid.status_code == 200
    oid = paid.json()["order_id"]
    assert client.get("/jcc/orders").json()["received_cents"] == 4_250
    refunded = client.post(f"/jcc/orders/{oid}/refund").json()
    assert refunded["status"] == "refunded" and refunded["refunded_cents"] == 4_250
    assert client.get("/jcc/orders").json()["received_cents"] == 0


# ---- Counter QR ------------------------------------------------------------------------------
def test_counter_qr_is_permanent_and_takes_any_amount(client):
    connect(client)
    q = client.get("/jcc/counter").json()
    assert q["svg"].lstrip().startswith("<svg") and "Payment QR code" in q["svg"]
    assert q["url"] == f"http://localhost:3000/pay/{q['link_id']}"
    assert client.get("/jcc/counter").json()["link_id"] == q["link_id"]  # permanent

    page = client.get(f"/jcc/pay/{q['link_id']}").json()
    assert page["kind"] == "counter" and page["amount_cents"] is None

    assert client.post(f"/jcc/mock/pay/{q['link_id']}", json={}).status_code == 422
    too_much = {"amount_cents": 10_000_01}
    assert client.post(f"/jcc/mock/pay/{q['link_id']}", json=too_much).status_code == 422

    before = client.get("/forecast").json()["summary"]["opening_balance_cents"]
    res = client.post(
        f"/jcc/mock/pay/{q['link_id']}", json={"method": "google_pay", "amount_cents": 3_600}
    ).json()
    assert res["status"] == "paid" and res["kind"] == "counter"
    assert client.get("/forecast").json()["summary"]["opening_balance_cents"] == before + 3_600


def test_ids_are_validated(client):
    assert client.get("/jcc/pay/../../etc").status_code == 404
    assert client.get("/jcc/pay/not-an-id").status_code == 404
    assert client.post("/jcc/mock/pay/not-an-id", json={}).status_code == 404


# ---- Assistant -------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("question", "lang"), [("Did the hotel pay?", "en"), ("Πλήρωσε το ξενοδοχείο;", "el")]
)
def test_assistant_answers_from_the_jcc_order_status(client, question, lang):
    connect(client)
    _, order_id = hotel_link(client)

    def ask() -> dict:
        res = client.post(
            "/assistant/chat",
            json={
                "messages": [{"role": "user", "content": question}],
                "lang": lang,
                "workspace": "business",
            },
        )
        assert res.status_code == 200, res.text
        return res.json()

    a = ask()
    assert ("Not yet" if lang == "en" else "Όχι ακόμα") in a["reply"]

    client.post(f"/jcc/mock/pay/{order_id}", json={"method": "card"})
    a = ask()
    assert ("Yes" if lang == "en" else "Ναι") in a["reply"]
    assert "Ledra Avenue Hotel" in a["reply"]
