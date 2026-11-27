import asyncio
from datetime import date

import pytest

from app.config import Settings
from app.integrations.bank.base import ConsentStatus, PaymentRequest, PaymentStatus
from app.integrations.bank.boc_sandbox import BocSandboxClient
from app.integrations.bank.mock import MockBankClient
from app.integrations.factory import build_bank_client, build_jinius_client
from app.integrations.jinius.api_client import JiniusApiClient
from app.integrations.jinius.base import InvoiceStatus
from app.integrations.jinius.empty import EmptyJiniusClient
from app.integrations.jinius.mock import MockJiniusClient


def run(coro):
    return asyncio.run(coro)


JINIUS = {"jinius_api_key": "k", "jinius_api_base_url": "https://jinius.test"}


def test_mock_mode_true_uses_mocks():
    s = Settings(mock_mode=True)
    assert isinstance(build_bank_client(s), MockBankClient)
    assert isinstance(build_jinius_client(s), MockJiniusClient)


def test_mock_mode_false_uses_real_clients():
    s = Settings(mock_mode=False, boc_story="off", **JINIUS)
    assert isinstance(build_bank_client(s), BocSandboxClient)
    assert isinstance(build_jinius_client(s), JiniusApiClient)


def test_jinius_real_client_is_a_stub_until_the_event_contract_arrives():
    s = Settings(mock_mode=False, boc_story="off", **JINIUS)
    with pytest.raises(NotImplementedError):
        run(build_jinius_client(s).list_invoices())


def test_pure_sandbox_without_jinius_credentials_has_no_invoices_rather_than_errors():
    s = Settings(mock_mode=False, boc_story="off", jinius_api_key="", jinius_api_base_url="")
    assert isinstance(build_jinius_client(s), EmptyJiniusClient)
    assert run(build_jinius_client(s).list_invoices()) == []


def test_mock_bank_consent_and_account_flow():
    bank = MockBankClient()
    req = run(bank.create_consent("http://localhost:3000/callback/boc"))
    assert req.authorize_url.startswith("http://localhost:3000/callback/boc?code=")

    consent = run(bank.complete_consent(req.subscription_id, "mock-auth-code"))
    assert consent.status == ConsentStatus.ACTIVE
    assert consent.account_ids

    accounts = run(bank.list_accounts(consent.subscription_id))
    balance = run(bank.get_balance(consent.subscription_id, accounts[0].account_id))
    assert isinstance(balance.available_cents, int)

    txs = run(
        bank.list_transactions(
            consent.subscription_id, accounts[0].account_id, date(2026, 1, 1), date(2026, 12, 31)
        )
    )
    assert txs and all(isinstance(t.amount_cents, int) for t in txs)
    assert txs == sorted(txs, key=lambda t: t.posting_date, reverse=True)


def test_mock_bank_payment_flow():
    bank = MockBankClient()
    payment = PaymentRequest(
        creditor_name="Supplier", creditor_account_id="123", amount_cents=1000, reference="ref"
    )
    init = run(bank.initiate_payment(payment, "http://localhost:3000/callback/boc"))
    assert run(bank.get_payment_status(init.payment_id)).status == (
        PaymentStatus.AUTHORIZATION_NEEDED
    )
    result = run(bank.execute_payment(init.payment_id, "mock-auth-code"))
    assert result.status == PaymentStatus.COMPLETED
    assert run(bank.get_payment_status(init.payment_id)).status == PaymentStatus.COMPLETED


def test_mock_jinius():
    jinius = MockJiniusClient()
    overdue = run(jinius.list_invoices(InvoiceStatus.OVERDUE))
    assert overdue and all(i.status == InvoiceStatus.OVERDUE for i in overdue)
    assert run(jinius.get_invoice(overdue[0].invoice_id)) == overdue[0]
    assert run(jinius.list_sales(date(2026, 11, 1), date(2026, 11, 30)))
