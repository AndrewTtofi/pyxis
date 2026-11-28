"""BocSandboxClient and the overlay mode against responses recorded live from the BoC sandbox
on 2026-11-27 (tests/fixtures/boc/live, docs/api-notes.md). No network: httpx.MockTransport."""

import asyncio
import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.config import get_settings
from app.integrations import factory
from app.integrations.bank.base import ConsentStatus, PaymentRequest, PaymentStatus
from app.integrations.bank.boc_sandbox import BankApiError, BocSandboxClient
from app.integrations.bank.mock import MockBankClient
from app.integrations.bank.overlay import OverlayBankClient

LIVE = Path(__file__).parent / "fixtures" / "boc" / "live"
BASE = "https://sandbox.test/df-boc-org-sb/sb/psd2"
SIGN = "https://sandbox.test/df-boc-org-sb/sb/jwssignverifyapi/sign"
REDIRECT = "http://localhost:3000/callback/boc"
SUB = "Subid000001-1795794400240"  # the id in the recorded fixtures
ACCOUNT = "351012345671"
USER_PRESENT = ("logintimestamp", "customerip", "customerdevice", "customersessionid")


def live(name: str):
    return json.loads((LIVE / name).read_text())


class LiveBoc:
    """Answers like the real sandbox did, including the PSD2 4-calls rule without the user."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.without_user: dict[str, int] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        method, path = request.method, request.url.path.split("/psd2")[-1]
        if request.url.path.endswith("/sign"):
            return httpx.Response(200, json=live("sign_mass_payment.json"))
        if path == "/oauth2/token":
            form = parse_qs(request.content.decode())
            user = form["grant_type"] == ["authorization_code"]
            return httpx.Response(
                200,
                json={
                    "token_type": "Bearer",
                    "access_token": "user-token" if user else "app-token",
                    "expires_in": 3600,
                    "scope": "UserOAuth2Security" if user else "TPPOAuth2Security",
                },
            )
        # More operations, recorded live on 2026-11-27 (docs/api-notes.md, "More operations")
        if (method, path) == ("POST", "/v1/payments/fundAvailability"):
            amount = json.loads(request.content)["transaction"]["amount"]
            if amount > 50_000:  # the sandbox account's available balance
                return httpx.Response(400, json=live("fund_availability_400.json"))
            return httpx.Response(200)
        if (method, path) == ("GET", "/v1/payments/utilityBillCompanies"):
            return httpx.Response(200, json=live("utility_bill_companies.json"))
        if (method, path) == ("POST", "/v1/payments/standingOrder/initiate"):
            return httpx.Response(200, json=live("standing_order_initiated.json"))
        if (method, path) == ("POST", "/v1/payments/groupPayments"):
            return httpx.Response(200, json=live("group_payment_created.json"))
        if method == "DELETE" and path.startswith("/v1/b2bPayments/"):
            return httpx.Response(200)
        if (method, path) == ("GET", "/v1/accounts/351012345675"):
            return httpx.Response(200, json=live("account_loan.json"))
        if path.startswith("/v1/accounts"):
            if not all(h in request.headers for h in USER_PRESENT):
                n = self.without_user[path] = self.without_user.get(path, 0) + 1
                if n > 4:
                    return httpx.Response(400, json=live("statement_limit_400.json"))
            if path == "/v1/accounts":
                return httpx.Response(200, json=live("accounts.json"))
            if path.endswith("/balance"):
                return httpx.Response(200, json=live("balance.json"))
            if path.endswith("/statement"):
                return httpx.Response(200, json=live("statement.json"))
        routes = {
            ("POST", "/v1/subscriptions"): (201, "subscription_created.json"),
            ("GET", f"/v1/subscriptions/{SUB}"): (200, "subscription_get.json"),
            ("PATCH", f"/v1/subscriptions/{SUB}"): (200, "subscription_patched.json"),
            ("GET", "/v1/massPayments"): (200, "mass_payment_status.json"),
        }
        if (method, path) == ("POST", "/v1/massPayments"):
            return httpx.Response(200)  # the live sandbox answers 200 with an empty body
        if (method, path) == ("POST", "/v1/subscriptions"):
            body = live("subscription_created.json") | {"subscriptionId": SUB}
            return httpx.Response(201, json=body)
        if (method, path) not in routes:
            return httpx.Response(404, json={"error": "not found"})
        status, name = routes[(method, path)]
        return httpx.Response(status, json=live(name))

    def find(self, method: str, suffix: str) -> httpx.Request:
        return next(c for c in self.calls if c.method == method and c.url.path.endswith(suffix))

    def count(self, method: str, suffix: str) -> int:
        return sum(c.method == method and c.url.path.endswith(suffix) for c in self.calls)


def client_for(fake: LiveBoc, **kw) -> BocSandboxClient:
    return BocSandboxClient(
        base_url=BASE,
        client_id="cid",
        client_secret="secret",
        redirect_uri=REDIRECT,
        sign_url=SIGN,
        origin_user_id="999999",
        transport=httpx.MockTransport(fake),
        **kw,
    )


def run(coro):
    return asyncio.run(coro)


# --- The client ----------------------------------------------------------------------
def test_authorize_url_has_the_exact_shape_the_gateway_accepts():
    """A percent-encoded redirect_uri, or `state` after the subscription id, gives
    `?error=badstate` after the user consents (found live)."""
    req = run(client_for(LiveBoc()).create_consent(REDIRECT, "st-1"))
    query = urlparse(req.authorize_url).query
    assert query == (
        "response_type=code&redirect_uri=http://localhost:3000/callback/boc"
        "&scope=UserOAuth2Security&client_id=cid&state=st-1"
        f"&subscriptionid={SUB}"
    )
    # Without a state the order is the same, just without it.
    req = run(client_for(LiveBoc()).create_consent(REDIRECT))
    assert "client_id=cid&subscriptionid=" in req.authorize_url


def test_consent_with_recorded_responses_goes_active():
    fake = LiveBoc()
    consent = run(client_for(fake).complete_consent(SUB, "code"))
    assert consent.status == ConsentStatus.ACTIVE
    assert consent.account_ids == [ACCOUNT]
    assert fake.find("PATCH", SUB).headers["authorization"] == "Bearer user-token"


def test_account_reads_are_user_present_and_cached():
    fake = LiveBoc()
    bank = client_for(fake)
    for _ in range(6):  # more than the sandbox's 4 unattended calls
        accounts = run(bank.list_accounts(SUB))
        balance = run(bank.get_balance(SUB, ACCOUNT))
    assert [a.account_id for a in accounts] == [ACCOUNT]
    assert accounts[0].iban == "CY11002003510000000012345671"
    assert (balance.available_cents, balance.current_cents) == (5_000_000, 5_000_000)  # EUR 50,000
    assert fake.count("GET", "/v1/accounts") == 1  # cached
    sent = fake.find("GET", "/v1/accounts")
    assert all(sent.headers[h] for h in USER_PRESENT)


def test_without_cache_the_user_present_headers_avoid_the_4_call_limit():
    fake = LiveBoc()
    bank = client_for(fake, ais_cache_seconds=0)
    for _ in range(6):
        txs = run(bank.list_transactions(SUB, ACCOUNT, date(2020, 1, 1), date(2020, 12, 31)))
    assert fake.count("GET", "/statement") == 6
    assert len(txs) == 11 and all(t.amount_cents > 0 for t in txs)  # all CREDIT in 2020
    assert txs[0].posting_date >= txs[-1].posting_date


def test_the_limit_error_is_a_bank_api_error():
    fake = LiveBoc()
    bank = client_for(fake, ais_cache_seconds=0)
    bank._user_present_headers = lambda: {}  # type: ignore[method-assign]
    for _ in range(4):
        run(bank.list_accounts(SUB))
    with pytest.raises(BankApiError) as e:
        run(bank.list_accounts(SUB))
    assert e.value.status == 400 and "user participation" in e.value.body


def test_mass_payment_reads_the_per_payment_status_after_the_empty_201():
    fake = LiveBoc()
    payments = [
        PaymentRequest(
            debtor_account_id=ACCOUNT,
            creditor_name="Pentadaktylos Flour Mills Ltd",
            creditor_account_id="CY17002001280000001200527600",
            creditor_bank_id="BCYPCY2N",
            amount_cents=184_000,
            reference="BILL-F1 flour",
            execution_date=date(2026, 12, 3),
            end_to_end_id="BILL-F1",
        ),
        PaymentRequest(
            debtor_account_id=ACCOUNT,
            creditor_name="Troodos Dairy Co-op",
            creditor_account_id="CY21005001110000000412345601",
            creditor_bank_id="HEBACY2N",
            amount_cents=96_000,
            reference="BILL-D1 dairy",
            execution_date=date(2026, 12, 5),
            end_to_end_id="BILL-D1",
        ),
    ]
    result = run(client_for(fake).submit_bulk_payment(payments, subscription_id=SUB))
    assert result.status == PaymentStatus.PENDING and result.raw_status == "PDNG"
    assert result.payment_count == 2 and result.total_cents == 280_000
    assert result.valid_count == 2 and result.invalid_count == 0
    assert len(result.payment_ids) == 2 and result.bank_reference == result.batch_id

    status_call = fake.find("GET", "/v1/massPayments")
    assert status_call.url.params["filename"] == result.batch_id
    assert status_call.headers["subscriptionid"] == SUB


def test_a_batch_with_only_invalid_payments_is_rejected():
    fake = LiveBoc()
    rejected = live("mass_payment_status.json") | {
        "numberOfValidPayments": 0,
        "numberOfInvalidPayments": 2,
    }
    bank = client_for(fake)
    bank._transport = httpx.MockTransport(
        lambda r: (
            httpx.Response(200, json=rejected)
            if r.method == "GET" and r.url.path.endswith("/massPayments")
            else fake(r)
        )
    )
    pay = PaymentRequest(
        debtor_account_id=ACCOUNT,
        creditor_name="X",
        creditor_account_id="1",
        amount_cents=100,
        reference="r",
    )
    assert run(bank.submit_bulk_payment([pay], SUB)).status == PaymentStatus.REJECTED


# --- The overlay client ----------------------------------------------------------------
def test_overlay_puts_the_story_on_the_real_account():
    fake = LiveBoc()
    story = MockBankClient(today=date(2026, 11, 27))
    bank = OverlayBankClient(client_for(fake), story)

    accounts = run(bank.list_accounts(SUB))
    assert [(a.account_id, a.name) for a in accounts] == [(ACCOUNT, "ANDREAS MICHAEL")]

    balance = run(bank.get_balance(SUB, ACCOUNT))
    story_main = run(story.list_accounts("x"))[0].account_id
    assert balance.account_id == ACCOUNT
    assert balance.current_cents == run(story.get_balance("x", story_main)).current_cents
    assert fake.count("GET", "/balance") == 1  # the balance call itself is real

    txs = run(bank.list_transactions(SUB, ACCOUNT, date(2026, 5, 1), date(2026, 11, 27)))
    assert len(txs) > 100 and {t.account_id for t in txs} == {ACCOUNT}
    assert fake.count("GET", "/statement") == 0


# --- The app in overlay mode, end to end -------------------------------------------------
@pytest.fixture
def overlay(monkeypatch):
    """MOCK_MODE=false + BOC_STORY=overlay, with the BoC sandbox answered by LiveBoc."""
    fake = LiveBoc()
    settings = get_settings()
    monkeypatch.setattr(settings, "mock_mode", False)
    monkeypatch.setattr(settings, "boc_story", "overlay")
    real = factory.BocSandboxClient
    monkeypatch.setattr(
        factory,
        "BocSandboxClient",
        lambda **kw: real(**kw, transport=httpx.MockTransport(fake)),
    )
    factory.get_bank_client.cache_clear()
    factory.get_jinius_client.cache_clear()
    factory.get_offers_provider.cache_clear()
    yield fake
    factory.get_bank_client.cache_clear()
    factory.get_jinius_client.cache_clear()
    factory.get_offers_provider.cache_clear()


def connect(client) -> dict:
    body = client.post("/bank/connect").json()
    q = parse_qs(urlparse(body["authorize_url"]).query)
    assert q["redirect_uri"] == [REDIRECT] and q["subscriptionid"] == [SUB]
    res = client.post("/bank/callback", json={"code": "live-code", "state": q["state"][0]})
    assert res.status_code == 200
    return res.json()


def test_overlay_mode_keeps_the_demo_story_on_live_bank_calls(client, overlay):
    assert client.get("/integrations").json()["story"] == "overlay"
    assert client.get("/bank/status").json()["story"] == "overlay"
    conn = connect(client)
    assert conn["connected"] and conn["story"] == "overlay" and conn["mock_mode"] is False

    accounts = client.get("/bank/accounts").json()
    assert [a["account"]["account_id"] for a in accounts] == [ACCOUNT]

    s = client.get("/forecast").json()["summary"]
    # The demo story's numbers (tests/test_forecast.py): EUR 4,607 short on 12 February.
    assert s["today"] == "2026-11-27"
    assert (s["lowest_date"], s["gap_cents"]) == ("2027-02-12", 460_713)

    # The supplier run goes to the sandbox: signed, posted, status read back.
    proposals = client.post("/agents/run").json()
    batch = next(p for p in proposals if p["kind"] == "payments.batch")
    result = client.post(f"/proposals/{batch['id']}/approve").json()
    assert result["status"] == "executed", result
    assert result["result"]["raw_status"] == "PDNG"
    assert len(result["result"]["bank_payment_ids"]) == 2
    signed = json.loads(overlay.find("POST", "/sign").content)
    assert {m["debtor"]["accountId"] for m in signed["massPayments"]} == {ACCOUNT}
    posted = overlay.find("POST", "/v1/massPayments")
    assert posted.headers["subscriptionid"] == SUB

    assert client.post("/demo/reset").status_code == 200  # allowed with the demo story


def test_pure_sandbox_mode_is_labelled_and_reset_is_refused(client, overlay, monkeypatch):
    monkeypatch.setattr(get_settings(), "boc_story", "off")
    assert client.get("/integrations").json()["story"] == "sandbox"
    assert client.get("/bank/status").json()["story"] == "sandbox"
    assert client.post("/demo/reset").status_code == 403


def test_mock_mode_is_labelled_demo(client):
    assert client.get("/bank/status").json()["story"] == "demo"
    assert client.get("/integrations").json()["story"] == "demo"


def test_overlay_lists_only_the_main_account_when_the_user_ticks_several():
    fake = LiveBoc()
    other = live("accounts.json")[0] | {
        "accountId": "351092345676",
        "accountType": "Fixed Deposit",
        "accountName": "DEMETRIS KOSTA",
    }
    many = [other, *live("accounts.json")]
    live_client = client_for(fake)
    live_client._transport = httpx.MockTransport(
        lambda r: (
            httpx.Response(200, json=many)
            if r.method == "GET" and r.url.path.endswith("/v1/accounts")
            else fake(r)
        )
    )
    bank = OverlayBankClient(live_client, MockBankClient(today=date(2026, 11, 27)))
    assert [a.account_id for a in run(bank.list_accounts(SUB))] == [ACCOUNT]


# --- More operations (B1-B7), replaying the responses recorded live on 2026-11-27 ---------------
def _with_accounts(fake: LiveBoc, accounts: list[dict]) -> BocSandboxClient:
    c = client_for(fake)
    c._transport = httpx.MockTransport(
        lambda r: (
            httpx.Response(200, json=accounts)
            if r.method == "GET" and r.url.path.endswith("/v1/accounts")
            else fake(r)
        )
    )
    return c


SAVINGS = live("accounts.json")[0] | {"accountId": "351012345673", "accountType": "SAVINGS"}
LOAN = live("accounts.json")[0] | {"accountId": "351012345675", "accountType": "Loan"}


def test_funds_check_uses_the_banks_answer():
    fake = LiveBoc()
    c = client_for(fake)
    ok = run(c.check_funds(SUB, ACCOUNT, 120_000))
    assert ok.available and ok.source == "bank"
    req = fake.find("POST", "/v1/payments/fundAvailability")
    assert json.loads(req.content) == {
        "bankId": "BCYPCY2N",
        "accountId": ACCOUNT,
        "transaction": {"amount": 1200.0, "currency": "EUR"},
    }
    assert req.headers["subscriptionid"] == SUB
    assert all(h in req.headers for h in USER_PRESENT)
    no = run(c.check_funds(SUB, ACCOUNT, 9_000_000))
    assert not no.available  # HTTP 400 errorCode 011


def test_overlay_funds_check_also_respects_the_story_balance():
    fake = LiveBoc()
    bank = OverlayBankClient(client_for(fake), MockBankClient(today=date(2026, 11, 27)))
    # EUR 20,000: the sandbox account (EUR 50,000) covers it, the story's EUR 11,000 doesn't
    r = run(bank.check_funds(SUB, ACCOUNT, 2_000_000))
    assert not r.available and r.available_cents == 1_100_000
    assert fake.find("POST", "/v1/payments/fundAvailability")  # the real call was made
    assert run(bank.check_funds(SUB, ACCOUNT, 100_000)).available


def test_utility_billers_and_a_bill_payment():
    fake = LiveBoc()
    c = client_for(fake)
    billers = {b.code: b for b in run(c.list_utility_billers(SUB))}
    assert billers["19"].name == "Electricity Authority" and billers["19"].account_check_digit
    assert len(billers) == 24
    result = run(
        c.pay_utility_bill(
            PaymentRequest(
                debtor_account_id=ACCOUNT,
                creditor_name="Electricity Authority",
                creditor_account_id="7012345678",
                company_code="19",
                amount_cents=10_840,
                reference="Bill 7012345678",
                execution_date=date(2026, 12, 22),
                end_to_end_id="util-19-2026-12-22",
            ),
            SUB,
        )
    )
    assert result.raw_status == "PDNG"
    row = json.loads(fake.find("POST", "/sign").content)["massPayments"][0]
    assert row["massPaymentCreditor"] == {
        "bankId": "BCYPCY2N",
        "accountId": "7012345678",
        "companyCode": "19",
        "beneficiaryName": "Electricity Authority",
    }
    assert row["executionDate"] == "22/12/2026"


def test_standing_order_is_signed_and_initiated():
    from app.integrations.bank.base import StandingOrderRequest

    fake = LiveBoc()
    c = _with_accounts(fake, [*live("accounts.json"), SAVINGS])
    r = run(
        c.create_standing_order(
            StandingOrderRequest(
                creditor_name="Savings: Summer in Crete",
                amount_cents=15_000,
                start_date=date(2026, 12, 1),
                last_date=date(2027, 7, 1),
                description="Pyxis goal: Summer in Crete",
                reference="PYXISGOAL1",
            ),
            SUB,
        )
    )
    assert r.raw_status == "PDNG" and r.authorization_needed
    assert r.order_id == "da6cebbd-6c16-4c50-95a2-255ec247fe5e"
    assert (r.debtor_account_id, r.creditor_account_id) == (ACCOUNT, "351012345673")
    signed = json.loads(fake.find("POST", "/sign").content)
    assert signed["frequency"] == "MONTHLY" and signed["recurringAmount"]["amount"] == 150.0
    assert signed["startDate"] == "01/12/2026" and signed["lastPaymentDate"] == "01/07/2027"
    posted = fake.find("POST", "/v1/payments/standingOrder/initiate")
    assert "customerip" in posted.headers and posted.headers["subscriptionid"] == SUB


def test_payroll_group_payment():
    from app.integrations.bank.base import GroupPaymentLine, GroupPaymentRequest

    fake = LiveBoc()
    r = run(
        client_for(fake).submit_group_payment(
            GroupPaymentRequest(
                debtor_account_id=ACCOUNT,
                execution_date=date(2026, 12, 18),
                company_id="CY10000000X",
                company_name="Maria's Bakery",
                reference="PAYROLL-20261218",
                lines=[
                    GroupPaymentLine(name="Eleni K.", iban="CY1100", amount_cents=130_000),
                    GroupPaymentLine(name="Nikos P.", iban="CY3400", amount_cents=120_000),
                ],
            ),
            SUB,
        )
    )
    assert r.status == PaymentStatus.COMPLETED and r.raw_status == "CPLT"
    assert r.total_cents == 250_000 and r.count == 2
    body = json.loads(fake.find("POST", "/sign").content)
    assert body["type"] == "PAYROLL" and body["totalAmount"] == "2500.00"
    assert body["executionDate"] == "18/12/2026"
    assert fake.find("POST", "/v1/payments/groupPayments").headers["originuserid"] == "999999"


def test_cancel_a_pending_b2b_payment():
    fake = LiveBoc()
    done = run(client_for(fake).cancel_bulk_payment(SUB, "PYXIS1", ["p-1", "p-2"]))
    assert done == ["p-1", "p-2"]
    deletes = [r for r in fake.calls if r.method == "DELETE"]
    assert [r.url.path.rsplit("/", 1)[-1] for r in deletes] == ["p-1", "p-2"]


def test_loan_facts_from_the_loan_account():
    fake = LiveBoc()
    loans = run(_with_accounts(fake, [*live("accounts.json"), LOAN]).list_loans(SUB))
    assert len(loans) == 1
    loan = loans[0]
    assert loan.account_id == "351012345675" and loan.remaining_installments == 6
    assert loan.next_payment_date == date(2018, 12, 9) and loan.maturity_date == date(2019, 11, 9)
    assert loan.balance_cents == 5_000_000 and loan.interest_rate_pct is None


def test_a_consent_without_the_needed_account_says_how_to_fix_it():
    from app.integrations.bank.boc_sandbox import BankApiError
    from app.routers.bank import _bank_error

    e = _bank_error(BankApiError("GET", "accounts", 409, "No savings account in the consent"))
    assert e.status_code == 409
    assert "doesn't include a savings account" in e.detail and "Reconnect" in e.detail
    assert _bank_error(BankApiError("POST", "x", 500, "boom")).detail == "Bank API error (HTTP 500)"
