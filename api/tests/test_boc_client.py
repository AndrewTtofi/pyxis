"""BocSandboxClient against recorded/documented BoC response shapes (no network)."""

import asyncio
import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.integrations.bank import boc_parsing as p
from app.integrations.bank.base import ConsentStatus
from app.integrations.bank.boc_sandbox import BankApiError, BocSandboxClient

FIX = Path(__file__).parent / "fixtures" / "boc"
BASE = "https://sandbox.test/psd2"


def fixture(name: str):
    return json.loads((FIX / name).read_text())


class FakeBoc:
    """Routes requests to fixtures and records what was sent."""

    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path, method = request.url.path.removeprefix("/psd2"), request.method
        if path == "/oauth2/token":
            form = parse_qs(request.content.decode())
            token = "user-token" if form["grant_type"] == ["authorization_code"] else "app-token"
            return httpx.Response(200, json={**fixture("token.json"), "access_token": token})
        routes = {
            ("POST", "/v1/subscriptions"): (201, "subscription_created.json"),
            ("GET", "/v1/subscriptions/SUB1"): (200, "subscription_get.json"),
            ("PATCH", "/v1/subscriptions/SUB1"): (200, "subscription_patched.json"),
            ("GET", "/v1/accounts"): (200, "accounts.json"),
            ("GET", "/v1/accounts/351012345671/balance"): (200, "balance.json"),
            ("GET", "/v1/accounts/351012345671/statement"): (200, "statement.json"),
        }
        if request.url.path.endswith("/sign"):
            body = json.loads(request.content)
            return httpx.Response(
                200,
                json={
                    "payload": "eyJ0ZXN0IjoxfQ",
                    "signatures": [{"protected": "eyJhbGciOiJSUzI1NiJ9", "signature": "sig"}],
                    "_echo": body,
                },
            )
        if (method, path) == ("POST", "/v1/massPayments"):
            return httpx.Response(201, json={"status": "PENDING", "refNumber": "MP123"})
        if (method, path) == ("POST", "/v1/payments/initiate"):
            return httpx.Response(
                200,
                json={
                    "authCodeNeeded": True,
                    "payment": {"paymentId": "PAY1", "charges": [{"name": "fee", "value": 1.5}]},
                },
            )
        if (method, path) == ("POST", "/v1/payments/PAY1/execute"):
            return httpx.Response(
                200, json={"code": "CPLT", "description": ["ok"], "refNumber": "R9"}
            )
        if (method, path) == ("DELETE", "/v1/subscriptions/SUB1"):
            return httpx.Response(204)
        if (method, path) not in routes:
            return httpx.Response(404, json={"error": "not found"})
        status, name = routes[(method, path)]
        return httpx.Response(status, json=fixture(name))

    def find(self, method: str, path: str) -> httpx.Request:
        return next(c for c in self.calls if c.method == method and c.url.path.endswith(path))


def make_client(fake: FakeBoc) -> BocSandboxClient:
    return BocSandboxClient(
        base_url=BASE,
        client_id="cid",
        client_secret="secret",
        redirect_uri="http://localhost:3000/callback/boc",
        sign_url="https://sandbox.test/sign",
        origin_user_id="999999",
        transport=httpx.MockTransport(fake),
    )


def run(coro):
    return asyncio.run(coro)


def test_create_consent_builds_authorize_url_and_sends_headers():
    fake = FakeBoc()
    req = run(make_client(fake).create_consent("http://localhost:3000/callback/boc"))

    assert req.subscription_id == "Subid000001-1700000000000"
    url = urlparse(req.authorize_url)
    q = parse_qs(url.query)
    assert url.path.endswith("/oauth2/authorize")
    assert q["subscriptionid"] == [req.subscription_id]
    assert q["scope"] == ["UserOAuth2Security"]
    assert q["client_id"] == ["cid"]

    token_form = parse_qs(fake.find("POST", "/oauth2/token").content.decode())
    assert token_form["grant_type"] == ["client_credentials"]
    assert token_form["scope"] == ["TPPOAuth2Security"]

    sent = fake.find("POST", "/v1/subscriptions")
    assert sent.headers["authorization"] == "Bearer app-token"
    assert sent.headers["originuserid"] == "999999"
    assert sent.headers["journeyid"] and sent.headers["timestamp"].isdigit()
    assert json.loads(sent.content)["accounts"]["transactionHistory"] is True


def test_complete_consent_uses_user_token_only_for_patch():
    fake = FakeBoc()
    consent = run(make_client(fake).complete_consent("SUB1", "the-code"))

    assert consent.status == ConsentStatus.ACTIVE
    assert consent.account_ids == ["351012345671", "351092345672"]
    assert consent.expires_on == date(2027, 5, 26)

    assert fake.find("GET", "/v1/subscriptions/SUB1").headers["authorization"] == (
        "Bearer app-token"
    )
    patch = fake.find("PATCH", "/v1/subscriptions/SUB1")
    assert patch.headers["authorization"] == "Bearer user-token"
    body = json.loads(patch.content)
    assert body["status"] == "INPROGRESS"
    assert body["selectedAccounts"] == [
        {"accountId": "351012345671"},
        {"accountId": "351092345672"},
    ]


def test_app_token_is_cached():
    fake = FakeBoc()
    client = make_client(fake)
    run(client.list_accounts("SUB1"))
    run(client.list_accounts("SUB1"))
    assert sum(c.url.path.endswith("/oauth2/token") for c in fake.calls) == 1


def test_accounts_balance_and_statement_are_normalised():
    fake = FakeBoc()
    client = make_client(fake)

    accounts = run(client.list_accounts("SUB1"))
    assert [a.account_id for a in accounts] == ["351012345671", "351092345672"]
    assert accounts[0].iban == "CY11002003510000000012345671"
    assert fake.find("GET", "/v1/accounts").headers["subscriptionid"] == "SUB1"

    balance = run(client.get_balance("SUB1", "351012345671"))
    assert (balance.available_cents, balance.current_cents) == (1250050, 1275050)

    start, end = date(2026, 11, 1), date(2026, 11, 30)
    txs = run(client.list_transactions("SUB1", "351012345671", start, end))
    assert [(t.transaction_id, t.amount_cents) for t in txs] == [
        ("T3", -10),
        ("T2", -95000),
        ("T1", 182050),
    ]
    params = fake.find("GET", "/statement").url.params
    assert params["startDate"] == "01/11/2026" and params["endDate"] == "30/11/2026"


def test_http_errors_raise_bank_api_error():
    def failing(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json=fixture("token.json"))
        return httpx.Response(401, json={"error": "invalid token"})

    client = make_client(FakeBoc())
    client._transport = httpx.MockTransport(failing)
    with pytest.raises(BankApiError) as e:
        run(client.list_accounts("SUB1"))
    assert e.value.status == 401


@pytest.mark.parametrize(
    ("raw", "cents"),
    [(12.5, 1250), ("12,50", 1250), ("0.1", 10), (1820.555, 182056), (None, 0), (3, 300)],
)
def test_to_cents(raw, cents):
    assert p.to_cents(raw) == cents


def test_parse_date_formats():
    assert p.parse_date("02/11/2026") == date(2026, 11, 2)
    assert p.parse_date("2026-11-02T10:00:00") == date(2026, 11, 2)
    assert p.parse_date("") is None


def test_mass_payment_signs_then_posts_with_subscription():
    from app.integrations.bank.base import PaymentRequest, PaymentStatus

    fake = FakeBoc()
    payments = [
        PaymentRequest(
            debtor_account_id="351012345671",
            creditor_name="Flour Mill",
            creditor_account_id="CY17002001280000001200527600",
            creditor_bank_id="BCYPCY2N",
            amount_cents=192000,
            reference="BILL-0101",
            execution_date=date(2026, 12, 1),
        ),
        PaymentRequest(
            debtor_account_id="351012345671",
            creditor_name="Dairy",
            creditor_account_id="CY21005001110000000412345601",
            creditor_bank_id="HEBACY2N",
            amount_cents=48550,
            reference="BILL-0102",
            execution_date=date(2026, 12, 3),
        ),
    ]
    result = run(make_client(fake).submit_bulk_payment(payments, subscription_id="SUB1"))
    assert result.payment_count == 2 and result.total_cents == 240550
    assert result.status == PaymentStatus.PENDING and result.bank_reference == "MP123"

    signed = json.loads(next(c for c in fake.calls if c.url.path.endswith("/sign")).content)
    assert signed["numberOfTransactions"] == 2
    first = signed["massPayments"][0]
    assert first["amount"] == {"amount": 1920.0, "currency": "EUR"}
    assert first["executionDate"] == "01/12/2026"
    assert first["massPaymentCreditor"]["bankId"] == "BCYPCY2N"

    posted = fake.find("POST", "/v1/massPayments")
    assert posted.headers["subscriptionid"] == "SUB1"
    assert posted.headers["authorization"] == "Bearer app-token"
    assert set(json.loads(posted.content)) >= {"payload", "signatures"}


def test_single_payment_initiate_and_execute():
    from app.integrations.bank.base import PaymentRequest, PaymentStatus

    fake = FakeBoc()
    client = make_client(fake)
    pay = PaymentRequest(
        debtor_account_id="351012345671",
        creditor_name="X",
        creditor_account_id="48193222324233",
        creditor_bank_id="CITIUS33",
        amount_cents=3000,
        reference="test",
    )
    init = run(client.initiate_payment(pay, "http://localhost:3000/callback/boc"))
    assert init.payment_id == "PAY1" and init.charges_cents == 150
    assert "paymentid=PAY1" in init.authorize_url
    result = run(client.execute_payment("PAY1", "code"))
    assert result.status == PaymentStatus.COMPLETED and result.bank_reference == "R9"
    assert fake.find("POST", "/execute").headers["authorization"] == "Bearer user-token"
