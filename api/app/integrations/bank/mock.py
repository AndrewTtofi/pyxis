"""In-memory bank backed by the demo scenario (app/demo/scenario.py). Used when MOCK_MODE=true.

Consent and payment approval "succeed" immediately: the authorize URL points straight back
to the redirect URI with a fake code, so the app's callback flow can be exercised offline.
"""

from datetime import date, timedelta
from urllib.parse import urlencode
from uuid import uuid4

from app.demo.scenario import build_scenario
from app.integrations.bank.base import (
    Account,
    Balance,
    BankClient,
    BulkPaymentResult,
    Consent,
    ConsentRequest,
    ConsentStatus,
    GroupPaymentRequest,
    GroupPaymentResult,
    LoanFacts,
    PaymentInitiation,
    PaymentRequest,
    PaymentResult,
    PaymentStatus,
    StandingOrderRequest,
    StandingOrderResult,
    Transaction,
    UtilityBiller,
)

MOCK_AUTH_CODE = "mock-auth-code"

# The sandbox's own biller list (GET /v1/payments/utilityBillCompanies, recorded live on
# 2026-11-27), trimmed to the billers a Nicosia business or household pays.
MOCK_BILLERS = [
    UtilityBiller(code="16", name="Nicosia Municipality"),
    UtilityBiller(code="17", name="Nicosia Water Board"),
    UtilityBiller(code="18", name="CYTA", amount_check_digit=True, account_check_digit=True),
    UtilityBiller(code="19", name="Electricity Authority", account_check_digit=True),
    UtilityBiller(code="21", name="EPIC", amount_check_digit=True, account_check_digit=True),
    UtilityBiller(code="1", name="Cablenet", amount_check_digit=True, account_check_digit=True),
    UtilityBiller(code="33", name="Nicosia Sewerage Board", amount_check_digit=True),
]


class MockBankClient(BankClient):
    metrics_mode = "mock"  # pyxis_integration_calls{mode=...} (app/metrics.py)

    def __init__(self, today: date | None = None) -> None:
        scenario = build_scenario(today or date.today())
        self._accounts = list(scenario.accounts)
        self._balances = dict(scenario.balances)
        self._transactions = list(scenario.transactions)
        self._consents: dict[str, Consent] = {}
        self._payments: dict[str, PaymentResult] = {}
        self.cancelled: set[str] = set()
        self.standing_orders: list[StandingOrderResult] = []

    @staticmethod
    def _callback(redirect_uri: str, **params: str) -> str:
        return f"{redirect_uri}?{urlencode({'code': MOCK_AUTH_CODE, **params})}"

    # --- Consent ------------------------------------------------------------
    async def create_consent(self, redirect_uri: str, state: str = "") -> ConsentRequest:
        sub_id = f"mock-sub-{uuid4().hex[:8]}"
        self._consents[sub_id] = Consent(
            subscription_id=sub_id, status=ConsentStatus.PENDING, account_ids=[]
        )
        return ConsentRequest(
            subscription_id=sub_id,
            authorize_url=self._callback(redirect_uri, subscription_id=sub_id, state=state),
        )

    async def complete_consent(self, subscription_id: str, auth_code: str) -> Consent:
        consent = Consent(
            subscription_id=subscription_id,
            status=ConsentStatus.ACTIVE,
            account_ids=[a.account_id for a in self._accounts],
            expires_on=date.today() + timedelta(days=180),
        )
        self._consents[subscription_id] = consent
        return consent

    async def get_consent(self, subscription_id: str) -> Consent:
        return self._consents.get(subscription_id) or Consent(
            subscription_id=subscription_id,
            status=ConsentStatus.ACTIVE,
            account_ids=[a.account_id for a in self._accounts],
        )

    async def revoke_consent(self, subscription_id: str) -> None:
        consent = await self.get_consent(subscription_id)
        self._consents[subscription_id] = consent.model_copy(
            update={"status": ConsentStatus.REVOKED}
        )

    # --- Account information --------------------------------------------------
    async def list_accounts(self, subscription_id: str) -> list[Account]:
        return list(self._accounts)

    async def get_balance(self, subscription_id: str, account_id: str) -> Balance:
        return self._balances[account_id]

    async def list_transactions(
        self,
        subscription_id: str,
        account_id: str,
        start: date,
        end: date,
        max_count: int | None = None,
    ) -> list[Transaction]:
        txs = [
            t
            for t in self._transactions
            if t.account_id == account_id and start <= t.posting_date <= end
        ]
        txs.sort(key=lambda t: t.posting_date, reverse=True)
        return txs[:max_count] if max_count else txs

    # --- Payments -------------------------------------------------------------
    async def initiate_payment(
        self, payment: PaymentRequest, redirect_uri: str
    ) -> PaymentInitiation:
        payment_id = f"mock-pay-{uuid4().hex[:8]}"
        self._payments[payment_id] = PaymentResult(
            payment_id=payment_id, status=PaymentStatus.AUTHORIZATION_NEEDED
        )
        return PaymentInitiation(
            payment_id=payment_id,
            authorize_url=self._callback(redirect_uri, payment_id=payment_id),
        )

    async def execute_payment(self, payment_id: str, auth_code: str) -> PaymentResult:
        result = PaymentResult(
            payment_id=payment_id,
            status=PaymentStatus.COMPLETED,
            bank_reference=f"MOCKREF{uuid4().hex[:10].upper()}",
        )
        self._payments[payment_id] = result
        return result

    async def get_payment_status(self, payment_id: str) -> PaymentResult:
        return self._payments.get(payment_id) or PaymentResult(
            payment_id=payment_id, status=PaymentStatus.PENDING
        )

    async def submit_bulk_payment(
        self, payments: list[PaymentRequest], subscription_id: str | None = None
    ) -> BulkPaymentResult:
        batch_id = f"PYXIS{uuid4().hex[:8].upper()}"
        return BulkPaymentResult(
            batch_id=batch_id,
            status=PaymentStatus.PENDING,
            payment_count=len(payments),
            total_cents=sum(p.amount_cents for p in payments),
            bank_reference=f"MOCK-{batch_id}",
            raw_status="SUBMITTED",
        )

    # --- Further operations (demo: answered locally, shaped like the sandbox's answers) ----
    def _own(self, kind: str) -> str:
        return next(a.account_id for a in self._accounts if a.type.upper() == kind)

    async def list_utility_billers(self, subscription_id: str) -> list[UtilityBiller]:
        return list(MOCK_BILLERS)

    async def create_standing_order(
        self, order: StandingOrderRequest, subscription_id: str
    ) -> StandingOrderResult:
        result = StandingOrderResult(
            order_id=f"mock-so-{uuid4().hex[:8]}",
            reference=order.reference,
            status=PaymentStatus.COMPLETED,
            raw_status="ACTV",
            debtor_account_id=order.debtor_account_id or self._own("CURRENT"),
            creditor_account_id=order.creditor_account_id or self._own("SAVINGS"),
        )
        self.standing_orders.append(result)
        return result

    async def submit_group_payment(
        self, payment: GroupPaymentRequest, subscription_id: str
    ) -> GroupPaymentResult:
        return GroupPaymentResult(
            payment_id=f"mock-grp-{uuid4().hex[:8]}",
            status=PaymentStatus.COMPLETED,
            raw_status="CPLT",
            bank_reference=f"MOCKREF{uuid4().hex[:10].upper()}",
            count=len(payment.lines),
            total_cents=sum(x.amount_cents for x in payment.lines),
        )

    async def cancel_bulk_payment(
        self, subscription_id: str, batch_id: str, payment_ids: list[str]
    ) -> list[str]:
        ids = payment_ids or [batch_id]
        self.cancelled.update(ids)
        return ids

    async def list_loans(self, subscription_id: str) -> list[LoanFacts]:
        return []  # the demo bakery has no loan with the bank yet
