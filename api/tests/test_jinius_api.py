"""JiniusApiClient against the documented (and live-observed) Jinius response shapes. No network.

Fixtures in tests/fixtures/jinius: our own minimal JSON, from docs/jinius-api-reference.md.
"""

import asyncio
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from app.config import Settings
from app.integrations.factory import build_jinius_client, jinius_mode
from app.integrations.jinius import parsing, remittance
from app.integrations.jinius.api_client import JiniusApiClient, JiniusApiError
from app.integrations.jinius.base import (
    Bill,
    InvoiceStatus,
    JiniusUnavailable,
    RemittanceAdvice,
    RemittanceInvoice,
    RemittancePayment,
    ShopDraft,
    TenderRequest,
)
from app.integrations.jinius.composite import LiveJiniusClient, OverlayJiniusClient
from app.integrations.jinius.empty import EmptyJiniusClient
from app.integrations.jinius.mock import MockJiniusClient
from app.integrations.jinius.mock_store import MemoryStore

FIX = Path(__file__).parent / "fixtures" / "jinius"
BASE = "https://api.jinius.test"
INV1 = "11111111-1111-4111-8111-111111111111"
BILL1 = "44444444-4444-4444-8444-444444444444"


def fx(name: str):
    return json.loads((FIX / name).read_text())


def run(coro):
    return asyncio.run(coro)


class FakeJinius:
    """Routes requests to fixtures and records them. `routes[(method, path)]` overrides."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.tokens = 0
        self.routes: dict[tuple[str, str], httpx.Response | Exception] = {}
        self.reject_next_bearer = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path, method = request.url.path, request.method
        if path == "/oauth/token":
            self.tokens += 1
            return httpx.Response(
                200, json={**fx("token.json"), "access_token": f"jwt-{self.tokens}"}
            )
        if self.reject_next_bearer:
            self.reject_next_bearer = False
            return httpx.Response(401, text="")
        hit = self.routes.get((method, path))
        if isinstance(hit, Exception):
            raise hit
        if hit is not None:
            return hit
        q = dict(request.url.params)
        if path == "/v3/invoices/receivable":
            return httpx.Response(200, json=fx(f"receivable_p{q.get('page', '1')}.json"))
        if path == "/v3/invoices/payable":
            return httpx.Response(200, json=fx("payable.json"))
        if path == "/v3/marketplace/shops":
            return httpx.Response(200, json=fx("shops.json"))
        if path == "/v3/marketplace/orders/shop/2105":
            return httpx.Response(200, json=fx("orders.json"))
        if path == "/v3/remittances/processingIds":  # empty: 404 with the normal body (live)
            return httpx.Response(404, json={"remittanceProcessStatuses": []})
        return httpx.Response(404, json={"StatusCode": "NotFound", "Detail": "Document not found"})

    def of(self, path: str) -> list[httpx.Request]:
        return [c for c in self.calls if c.url.path == path]


@pytest.fixture
def fake() -> FakeJinius:
    return FakeJinius()


@pytest.fixture
def api(fake) -> JiniusApiClient:
    return JiniusApiClient(BASE, "cid", "csecret", transport=httpx.MockTransport(fake))


# ---- Auth ---------------------------------------------------------------------------------------
def test_token_is_client_credentials_form_and_bearer_is_sent(api, fake):
    run(api.list_shops())
    tok = fake.of("/oauth/token")[0]
    assert tok.method == "POST"
    assert tok.headers["content-type"].startswith("application/x-www-form-urlencoded")
    form = parse_qs(tok.content.decode())
    assert form == {"grant_type": ["client_credentials"], "client_id": ["cid"],
                    "client_secret": ["csecret"]}  # fmt: skip
    assert fake.of("/v3/marketplace/shops")[0].headers["authorization"] == "Bearer jwt-1"


def test_token_is_reused_then_renewed_before_it_expires(api, fake, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("app.integrations.jinius.api_client.time.monotonic", lambda: clock[0])
    api.cache_s = 0
    run(api.list_shops())
    run(api.list_shops())
    assert fake.tokens == 1
    clock[0] += 241  # expires_in 300 s, renewed 60 s early
    run(api.list_shops())
    assert fake.tokens == 2
    assert fake.of("/v3/marketplace/shops")[-1].headers["authorization"] == "Bearer jwt-2"


def test_a_401_gets_a_new_token_and_retries_once(api, fake):
    run(api.token())
    fake.reject_next_bearer = True
    assert run(api.list_shops())[0]["shopId"] == "2105"
    assert fake.tokens == 2


def test_refresh_token_is_used_when_jinius_gives_one_and_falls_back(api, fake):
    fake.routes = {}
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            form = parse_qs(request.content.decode())
            seen.append(form["grant_type"][0])
            if form["grant_type"] == ["refresh_token"]:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "a", "expires_in": 300,
                                             "refresh_token": "r"})  # fmt: skip
        return fake(request)

    c = JiniusApiClient(BASE, "cid", "s", transport=httpx.MockTransport(handler))
    run(c.token())
    run(c.token(force=True))
    assert seen == ["client_credentials", "refresh_token", "client_credentials"]


def test_bad_credentials_are_unavailable_not_a_500(fake):
    def handler(request):
        return httpx.Response(401, json={"error": "invalid_client", "error_description": "bad"})

    c = JiniusApiClient(BASE, "x", "y", transport=httpx.MockTransport(handler))
    with pytest.raises(JiniusUnavailable, match="401"):
        run(c.list_invoices())


# ---- Invoices, bills, sales, shop ---------------------------------------------------------------
def test_receivable_invoices_are_paged_and_mapped(api, fake):
    invoices = {i.number: i for i in run(api.list_invoices())}
    assert [dict(c.url.params)["page"] for c in fake.of("/v3/invoices/receivable")] == ["1", "2"]
    assert dict(fake.of("/v3/invoices/receivable")[0].url.params)["pageSize"] == "100"
    late = invoices["INV-1001"]  # due 2026-10-31, 250 of 1000 paid
    assert late.status == InvoiceStatus.OVERDUE and late.amount_cents == 75_000
    assert late.customer_name == "Nicosia Municipality" and late.customer_type == "public"
    assert late.customer_id == "20000002B" and late.due_date == date(2026, 10, 31)
    assert invoices["INV-1002"].customer_type == "private"
    paid = invoices["INV-0990"]
    assert paid.status == InvoiceStatus.PAID and paid.paid_date == date(2026, 9, 24)
    assert paid.amount_cents == 5950
    assert [i.number for i in run(api.list_invoices(InvoiceStatus.PAID))] == ["INV-0990"]


def test_open_invoice_status_depends_on_today():
    doc = fx("receivable_p1.json")["documents"][1]
    assert parsing.invoice_from_doc(doc, date(2026, 12, 1)).status == InvoiceStatus.OPEN
    assert parsing.invoice_from_doc(doc, date(2026, 12, 21)).status == InvoiceStatus.OVERDUE
    assert parsing.invoice_from_doc({**doc, "status": "Voided"}, date(2026, 12, 1)).status == (
        InvoiceStatus.CANCELLED
    )


def test_payable_invoices_become_unpaid_bills_with_tax_fields(api):
    bills = run(api.list_bills())
    assert [b.bill_id for b in bills] == [BILL1]  # the paid one is left out
    b = bills[0]
    assert (b.supplier_name, b.supplier_id, b.amount_cents) == (
        "Mill Test Ltd",
        "40000004D",
        52_500,
    )
    assert (b.supplier_vat, b.supplier_tin, b.supplier_reg_no) == (
        "40000004D", "40000004D", "HE400004",
    )  # fmt: skip
    assert b.source == "jinius" and b.supplier_iban == "" and b.invoice_number == "PF-77"
    assert b.due_date == date(2026, 12, 5) and b.description == "Flour, 40 sacks"


def test_list_responses_are_cached(api, fake):
    run(api.list_bills())
    run(api.list_bills())
    assert len(fake.of("/v3/invoices/payable")) == 1


def test_sales_are_marketplace_orders_without_amounts(api, fake):
    sales = run(api.list_sales(date(2026, 11, 1), date(2026, 11, 30)))
    assert [(s.sale_id, s.amount_cents, s.channel) for s in sales] == [
        ("00069224-A", 0, "Jinius marketplace")
    ]
    q = dict(fake.of("/v3/marketplace/orders/shop/2105")[0].url.params)
    assert (q["createdDateFrom"], q["createdDateTo"]) == ("2026-11-01", "2026-11-30")


def test_shop_is_read_and_creating_one_has_no_endpoint(api, fake):
    shop = run(api.get_shop())
    assert (shop.shop_id, shop.name, shop.city, shop.status) == ("2105", "maria's bakery",
                                                                  "Nicosia", "live")  # fmt: skip
    draft = ShopDraft(name="x", name_el="x", city="Nicosia", products=[])
    assert run(api.create_shop(draft)).shop_id == "2105"  # idempotent: the existing shop
    fake.routes[("GET", "/v3/marketplace/shops")] = httpx.Response(
        200, json={"shops": [], "pageResponse": None}
    )
    api.clear_cache()
    assert run(api.get_shop()) is None
    with pytest.raises(JiniusUnavailable, match="creating a shop"):
        run(api.create_shop(draft))


def test_get_invoice_not_found_is_a_keyerror(api, fake):
    with pytest.raises(KeyError):
        run(api.get_invoice("99999999-9999-4999-8999-999999999999"))  # 404
    with pytest.raises(KeyError):
        run(api.get_invoice("INV-0001"))  # not a GUID: never sent (Jinius answers 403 live)
    assert not fake.of("/v3/invoices/INV-0001")


def test_server_errors_and_timeouts_are_unavailable(api, fake):
    fake.routes[("GET", "/v3/invoices/receivable")] = httpx.Response(
        500, json={"StatusCode": "Internal", "Detail": "boom - try later"}
    )
    with pytest.raises(JiniusApiError) as e:
        run(api.list_invoices())
    assert e.value.status == 500 and e.value.code == "Internal" and "boom" in e.value.detail
    fake.routes[("GET", "/v3/invoices/payable")] = httpx.ConnectTimeout("slow")
    with pytest.raises(JiniusUnavailable, match="no answer"):
        run(api.list_bills())


def test_legal_entity_exists_needs_two_tax_fields(api, fake):
    assert run(api.legal_entity_exists(vat="1")) is False  # no call: Jinius would answer 400
    assert fake.of("/v3/legalEntities/exists") == []
    assert run(api.legal_entity_exists(vat="1", tin="1")) is False  # 404
    fake.routes[("GET", "/v3/legalEntities/exists")] = httpx.Response(200, text="true")
    assert run(api.legal_entity_exists(vat="1", reg_no="HE1")) is True
    q = dict(fake.of("/v3/legalEntities/exists")[-1].url.params)
    assert q == {"VatNumber": "1", "CompanyRegistrationNumber": "HE1"}


def test_network_status_knows_suppliers_from_payable_invoices(api):
    run(api.list_bills())
    members = run(api.network_status(["40000004D", "SUP-DAIRY"]))
    assert [(m.supplier_id, m.on_jinius) for m in members] == [("40000004D", True),
                                                               ("SUP-DAIRY", False)]  # fmt: skip


# ---- Payments and remittances -------------------------------------------------------------------
def _bill() -> Bill:
    return run(JiniusApiClient(BASE, "c", "s", transport=httpx.MockTransport(FakeJinius()))
               .list_bills())[0]  # fmt: skip


def test_mark_bill_paid_posts_a_manual_payment_once(api, fake):
    doc = fx("payable.json")["documents"][0]
    fake.routes[("GET", f"/v3/invoices/{BILL1}")] = httpx.Response(200, json=doc)
    fake.routes[("POST", f"/v3/invoices/{BILL1}/markAsPaid")] = httpx.Response(
        200, json={**doc, "status": "Approved"}
    )
    out = run(api.mark_bill_paid(_bill(), date(2026, 12, 5), "BATCH-1", "via BoC"))
    assert out == {"invoice_id": BILL1, "status": "Approved"}
    body = json.loads(fake.of(f"/v3/invoices/{BILL1}/markAsPaid")[0].content)
    assert body == {"paymentAmount": 525.0, "paymentMethod": "Other",
                    "invoicePaymentDate": "2026-12-05T00:00:00Z", "referenceNumber": "BATCH-1",
                    "comments": "via BoC"}  # fmt: skip
    paid = {**doc, "payments": [{"kind": "Manual", "amount": 525, "referenceNumber": "BATCH-1"}]}
    fake.routes[("GET", f"/v3/invoices/{BILL1}")] = httpx.Response(200, json=paid)
    assert run(api.mark_bill_paid(_bill(), date(2026, 12, 5), "BATCH-1"))["status"] == (
        "already_recorded"
    )
    assert len(fake.of(f"/v3/invoices/{BILL1}/markAsPaid")) == 1


def _advice() -> RemittanceAdvice:
    return RemittanceAdvice(
        remittance_advice_id="PXTEST1",
        created_at=datetime(2026, 12, 1, 9, 30, tzinfo=UTC),
        execution_date=date(2026, 12, 5),
        payments=[
            RemittancePayment(
                payment_reference="PXTEST1-1",
                debtor_account_number="351012345671",
                creditor_iban="CY17002001280000001200527600",
                creditor_name="Mill Test Ltd",
                amount_cents=52_500,
                supplier_name="Mill Test Ltd",
                supplier_vat="40000004D",
                supplier_tin="40000004D",
                invoices=[
                    RemittanceInvoice(
                        buyer_reference=BILL1,
                        supplier_invoice_number="PF-77",
                        amount_cents=52_500,
                        issue_date=date(2026, 11, 15),
                    )
                ],
            )
        ],
    )


def _file_of(request: httpx.Request) -> tuple[str, dict]:
    """The uploaded file's name and JSON from a multipart request."""
    m = re.search(
        rb'filename="([^"]+)"[^\r]*\r\n(?:[^\r]+\r\n)*\r\n(.*?)\r\n--', request.content, re.S
    )
    assert m, "no file part"
    return m.group(1).decode(), json.loads(m.group(2))


def test_remittance_file_follows_the_documented_format():
    f = parsing.remittance_file(_advice())
    assert f["groupHeader"] == {"remittanceAdviceId": "PXTEST1",
                                "creationDateTime": "2026-12-01T09:30:00",
                                "executionDate": "2026-12-05", "numberOfPayments": 1,
                                "totalAmount": 525.0}  # fmt: skip
    pay = f["payments"][0]
    assert pay["paymentDetails"]["debtorDetails"] == {"accountNumber": "351012345671"}
    assert pay["paymentDetails"]["paymentReference"] == "PXTEST1-1"
    assert pay["supplier"] == {
        "companyName": "Mill Test Ltd",
        "taxIdentificationNumber": "40000004D",
        "vatNumber": "40000004D",
    }
    assert pay["invoices"][0]["supplierInvoiceNumber"] == "PF-77"


def test_validate_remittance_uploads_the_file_without_paying(api, fake):
    fake.routes[("POST", "/v3/remittances/filevalidation")] = httpx.Response(
        200, json={"remittanceValidationStatus": "ValidationSuccessful", "validationErrors": None}
    )
    check = run(api.validate_remittance(_advice()))
    assert check.status == "ValidationSuccessful" and check.errors == []
    req = fake.of("/v3/remittances/filevalidation")[0]
    name, body = _file_of(req)
    assert name == "20261205_PXTEST1_PX.json"
    assert body["groupHeader"]["remittanceAdviceId"] == "PXTEST1"
    assert b'name="remittanceExecutionMethod"' in req.content
    assert fake.of("/v3/remittances") == []


def test_validate_remittance_without_payment_settings_is_unavailable(api, fake):
    fake.routes[("POST", "/v3/remittances/filevalidation")] = httpx.Response(
        400,
        json={
            "StatusCode": "InvalidArgument",
            "Detail": "OneBank payments deactivated. Please configure or re-authorize "
            "your OneBank payment settings",
        },  # fmt: skip
    )
    with pytest.raises(JiniusUnavailable, match="OneBank payments deactivated"):
        run(api.validate_remittance(_advice()))


def test_submit_remittance_and_poll_status(api, fake):
    fake.routes[("POST", "/v3/remittances")] = httpx.Response(
        202, json={"processingStatusId": "9b1c0000-0000-4000-8000-000000000001"}
    )
    sub = run(api.submit_remittance(_advice()))
    assert sub.processing_id == "9b1c0000-0000-4000-8000-000000000001"
    assert sub.batch_no == "PXTEST1" and not sub.already_submitted
    assert b'name="RemittanceExecutionMethod"' in fake.of("/v3/remittances")[0].content
    fake.routes[("GET", f"/v3/remittances/{sub.processing_id}")] = httpx.Response(
        200,
        json={"batchNo": "PXTEST1", "totalAmount": 525.0, "remittanceStatus": "Submitted",
              "validationErrors": [],
              "remittancePaymentsProgress": {"allRemittancePaymentsStatus": "Pending"}},
    )  # fmt: skip
    st = run(api.remittance_status(sub.processing_id))
    assert (st.status, st.payments_status) == ("Submitted", "Pending")


def test_submit_remittance_is_idempotent_per_batch_number(api, fake):
    pid = "9b1c0000-0000-4000-8000-000000000002"
    fake.routes[("GET", "/v3/remittances/processingIds")] = httpx.Response(
        200, json={"remittanceProcessStatuses": [{"batchNo": "PXTEST1", "processingId": pid,
                                                   "remittanceStatus": "Submitted"}]}
    )  # fmt: skip
    fake.routes[("GET", f"/v3/remittances/{pid}")] = httpx.Response(
        200, json={"batchNo": "PXTEST1", "remittanceStatus": "Submitted",
                   "remittancePaymentsProgress": {"allRemittancePaymentsStatus": "Completed"}}
    )  # fmt: skip
    sub = run(api.submit_remittance(_advice()))
    assert sub.already_submitted and sub.processing_id == pid and sub.payments_status == "Completed"
    assert fake.of("/v3/remittances") == []  # nothing posted twice


def test_empty_remittance_lists_answer_404_and_are_empty(api):
    assert run(api.sent_remittance_payments()) == []
    assert run(api.processing_ids("NOPE")) == []


# ---- Remittance from the BoC batch --------------------------------------------------------------
PAYLOAD = {
    "debtor_account_id": "3510-1234-5671",
    "total_cents": 152_500,
    "payments": [
        {"bill_id": BILL1, "supplier": "Mill Test Ltd", "iban": "CY17002001280000001200527600",
         "amount_cents": 52_500, "execution_date": "2026-12-05", "reference": "x"},
        {"bill_id": "BILL-0201", "supplier": "Pentadaktylos", "iban": "CY1700200128000000120052760",
         "amount_cents": 100_000, "execution_date": "2026-12-07", "reference": "y"},
    ],
}  # fmt: skip


def test_batch_becomes_one_advice_file_per_execution_date():
    files = remittance.advices(PAYLOAD, [_bill()], batch_id="PYX-B-77")
    assert [a.remittance_advice_id for a in files] == ["PYXB77D1", "PYXB77D2"]
    first = files[0].payments[0]
    assert first.debtor_account_number == "351012345671"
    assert (
        first.supplier_vat == "40000004D" and first.invoices[0].supplier_invoice_number == "PF-77"
    )
    assert files[1].payments[0].invoices[0].supplier_invoice_number == "BILL-0201"
    assert remittance.batch_key(PAYLOAD["payments"]) == remittance.batch_key(
        list(reversed(PAYLOAD["payments"]))
    )


def test_reflect_validates_and_marks_only_jinius_invoices_paid():
    j = MockJiniusClient(store=MemoryStore())
    demo_bill = Bill(bill_id="BILL-0201", supplier_id="S", supplier_name="P", supplier_iban="CY1",
                     description="d", due_date=date(2026, 12, 7), latest_date=date(2026, 12, 7),
                     amount_cents=100_000)  # fmt: skip
    out = run(remittance.reflect(j, PAYLOAD, [_bill(), demo_bill], batch_id="B1"))
    assert [f["status"] for f in out["files"]] == ["ValidationSuccessful"] * 2
    assert out["marked_paid"] == [{"invoice_id": BILL1, "status": "recorded"}]
    again = run(remittance.reflect(j, PAYLOAD, [_bill(), demo_bill], batch_id="B1"))
    assert again["marked_paid"][0]["status"] == "already_recorded"


def test_reflect_records_a_jinius_failure_instead_of_raising():
    out = run(remittance.reflect(EmptyJiniusClient(), PAYLOAD, [_bill()], batch_id="B1"))
    assert out["files"][0]["status"] == "not_validated"
    assert out["marked_paid"][0]["status"] == "failed"


def test_pay_mode_submits_once_per_batch_on_the_mock():
    j = MockJiniusClient(store=MemoryStore())
    first = run(remittance.pay(j, PAYLOAD, [_bill()]))["remittances"]
    assert [s["status"] for s in first] == ["Submitted", "Submitted"]
    again = run(remittance.pay(j, PAYLOAD, [_bill()]))["remittances"]
    assert all(s["already_submitted"] for s in again)


# ---- Factory, composite clients and the 503 mapping ---------------------------------------------
CREDS = {"jinius_api_base_url": BASE, "jinius_client_id": "c", "jinius_client_secret": "s"}


def test_factory_selection():
    assert isinstance(build_jinius_client(Settings(mock_mode=True, **CREDS)), MockJiniusClient)
    s = Settings(mock_mode=False, boc_story="overlay", **CREDS)
    assert isinstance(build_jinius_client(s), OverlayJiniusClient) and jinius_mode(s) == "overlay"
    s = Settings(mock_mode=False, boc_story="off", jinius_story="off", **CREDS)
    live = build_jinius_client(s)
    assert type(live) is LiveJiniusClient and jinius_mode(s) == "live"
    assert type(build_jinius_client(s, "import")) is LiveJiniusClient
    none = {"jinius_client_id": "", "jinius_client_secret": ""}
    s = Settings(mock_mode=False, boc_story="overlay", **none)
    assert isinstance(build_jinius_client(s), MockJiniusClient) and jinius_mode(s) == "demo"
    s = Settings(mock_mode=False, boc_story="off", **none)
    assert isinstance(build_jinius_client(s), EmptyJiniusClient) and jinius_mode(s) == "missing"
    # the deprecated API key alone no longer selects the real client
    s = Settings(mock_mode=False, boc_story="off", jinius_api_key="k", **none)
    assert isinstance(build_jinius_client(s), EmptyJiniusClient)


def _tender() -> TenderRequest:
    return TenderRequest(reference="r", category="flour", title="t", title_el="t", quantity=1,
                         unit="kg", unit_el="kg", invitees=[])  # fmt: skip


def test_live_client_keeps_mock_features_per_capability(api):
    mock = MockJiniusClient(store=MemoryStore())
    both = LiveJiniusClient(api, mock, {"tenders"})
    assert run(both.create_tender(_tender())).tender_id == "TND-0001"  # mock gateway
    with pytest.raises(JiniusUnavailable, match="supplier invitations"):
        run(both.invite_supplier("s", "n", "e@x.example", "m"))  # not mocked: 503
    assert run(both.get_shop()).shop_id == "2105"  # real shop
    assert both.feature_sources()["invites"] == "unavailable"
    assert both.feature_sources()["tenders"] == "mock"


def test_overlay_returns_the_demo_story_and_survives_a_live_failure(fake):
    fake.routes[("GET", "/v3/invoices/receivable")] = httpx.Response(503, text="down")
    live = JiniusApiClient(BASE, "c", "s", transport=httpx.MockTransport(fake))
    o = OverlayJiniusClient(live, MockJiniusClient(today=date(2026, 11, 27), store=MemoryStore()))
    invoices = run(o.list_invoices())
    assert invoices and all(not i.invoice_id.startswith("1111") for i in invoices)
    assert o.live_status["ok"] is False and "503" in o.live_status["error"]
    run(o.list_bills())
    assert o.live_status["ok"] is True and fake.of("/v3/invoices/payable")


def test_ledger_answers_503_when_jinius_is_down(client):
    from app.integrations.factory import get_jinius_client
    from app.main import app

    class Down(EmptyJiniusClient):
        async def list_invoices(self, status=None):
            raise JiniusApiError("GET", "/v3/invoices/receivable", 0, "ConnectError", "x")

    app.dependency_overrides[get_jinius_client] = lambda: Down()
    try:
        assert client.get("/ledger").status_code == 503
        assert client.get("/jinius/activity").status_code in (409, 503)
    finally:
        app.dependency_overrides.pop(get_jinius_client, None)


def test_unhandled_jinius_unavailable_is_a_503(client):
    from app.main import app

    @app.get("/__test_jinius_down")
    def _down():
        raise JiniusUnavailable("Jinius is down")

    r = client.get("/__test_jinius_down")
    assert r.status_code == 503 and r.json()["detail"] == "Jinius is down"


def _agent_ctx(mode: str, bank, jinius):
    from types import SimpleNamespace

    s = Settings(mock_mode=False, jinius_remittance_mode=mode, **CREDS)
    return SimpleNamespace(settings=s, bank=bank, jinius=jinius, subscription_id="SUB",
                           inputs=SimpleNamespace(bills=[_bill()]))  # fmt: skip


class _Bank:
    def __init__(self) -> None:
        self.calls = 0

    async def submit_bulk_payment(self, payments, subscription_id):
        from app.integrations.bank.base import BulkPaymentResult, PaymentStatus

        self.calls += 1
        return BulkPaymentResult(batch_id="BOC-B1", status=PaymentStatus.PENDING,
                                 payment_count=len(payments), total_cents=152_500)  # fmt: skip


def test_payments_agent_reflects_the_boc_batch_on_jinius():
    from app.agents.payments import PaymentsAgent

    bank, j = _Bank(), MockJiniusClient(store=MemoryStore())
    out = run(PaymentsAgent().execute(_agent_ctx("advice", bank, j), "payments.batch", PAYLOAD))
    assert bank.calls == 1 and out["batch_id"] == "BOC-B1"
    assert out["jinius"]["mode"] == "advice"
    assert out["jinius"]["marked_paid"] == [{"invoice_id": BILL1, "status": "recorded"}]


def test_payments_agent_pay_mode_uses_jinius_instead_of_the_boc_batch():
    from app.agents.payments import PaymentsAgent

    bank, j = _Bank(), MockJiniusClient(store=MemoryStore())
    out = run(PaymentsAgent().execute(_agent_ctx("pay", bank, j), "payments.batch", PAYLOAD))
    assert bank.calls == 0  # never both: nothing is paid twice
    assert out["channel"] == "jinius_remittance" and out["payment_count"] == 2


def test_payments_agent_does_nothing_on_jinius_in_mock_mode():
    from app.agents.payments import PaymentsAgent

    bank, j = _Bank(), MockJiniusClient(store=MemoryStore())
    ctx = _agent_ctx("pay", bank, j)
    ctx.settings = Settings(mock_mode=True, jinius_remittance_mode="pay", **CREDS)
    out = run(PaymentsAgent().execute(ctx, "payments.batch", PAYLOAD))
    assert bank.calls == 1 and "jinius" not in out
