"""Live BoC sandbox with the demo story layered on top (MOCK_MODE=false, BOC_STORY=overlay).

Every bank call is a real sandbox call: consent (subscription, the BoC login, PATCH), the
account list (real ids, IBANs and names), the balance call, and the supplier run (signer +
POST /v1/massPayments). Only the *numbers* of the business's main account come from the demo
scenario (app/demo/scenario.py): its balance figure and its 6-month history, remapped onto the
real sandbox account id. The sandbox account holds a flat EUR 50,000 and a handful of 2020 test
transfers, which can't tell the Maria's-bakery cash-gap story; the overlay keeps the pitch
numbers (the February gap in tests/test_forecast.py) while the bank plumbing is real.
Only that main account is listed: the sandbox test user's other accounts (EUR 50,000 each,
other owners' names) would otherwise sit next to the story's numbers and contradict them.

The UI labels this mode "BoC sandbox · demo story" (`story: "overlay"` on /bank/status and
/integrations), so nobody mistakes the scenario figures for the sandbox's.
"""

import logging
from datetime import date

from app.integrations.bank.base import (
    Account,
    Balance,
    BankClient,
    BulkPaymentResult,
    Consent,
    ConsentRequest,
    FundsCheck,
    GroupPaymentRequest,
    GroupPaymentResult,
    LoanFacts,
    PaymentInitiation,
    PaymentRequest,
    PaymentResult,
    StandingOrderRequest,
    StandingOrderResult,
    Transaction,
    UtilityBiller,
)
from app.integrations.bank.boc_sandbox import BocSandboxClient
from app.integrations.bank.mock import MockBankClient

log = logging.getLogger(__name__)

STORY_SUBSCRIPTION = "story"  # the mock ignores subscription ids


class OverlayBankClient(BankClient):
    def __init__(self, live: BocSandboxClient, story: MockBankClient) -> None:
        self.live = live
        self.story = story

    # --- helpers ------------------------------------------------------------------
    @staticmethod
    def _main(accounts: list[Account]) -> Account | None:
        """The account the story lands on: the same pick as the forecast (first CURRENT)."""
        if not accounts:
            return None
        return next((a for a in accounts if a.type.upper() == "CURRENT"), accounts[0])

    async def _main_live_id(self, subscription_id: str) -> str | None:
        main = self._main(await self.live.list_accounts(subscription_id))
        return main.account_id if main else None

    async def _story_main_id(self) -> str:
        main = self._main(await self.story.list_accounts(STORY_SUBSCRIPTION))
        assert main is not None
        return main.account_id

    # --- Consent: live ------------------------------------------------------------
    async def create_consent(self, redirect_uri: str, state: str = "") -> ConsentRequest:
        return await self.live.create_consent(redirect_uri, state)

    async def complete_consent(self, subscription_id: str, auth_code: str) -> Consent:
        return await self.live.complete_consent(subscription_id, auth_code)

    async def get_consent(self, subscription_id: str) -> Consent:
        return await self.live.get_consent(subscription_id)

    async def revoke_consent(self, subscription_id: str) -> None:
        await self.live.revoke_consent(subscription_id)

    # --- Account information: live accounts, story numbers on the main account -------
    async def list_accounts(self, subscription_id: str) -> list[Account]:
        main = self._main(await self.live.list_accounts(subscription_id))
        return [main] if main else []

    async def get_balance(self, subscription_id: str, account_id: str) -> Balance:
        live = await self.live.get_balance(subscription_id, account_id)  # the real call
        if account_id != await self._main_live_id(subscription_id):
            return live
        story = await self.story.get_balance(STORY_SUBSCRIPTION, await self._story_main_id())
        log.info(
            "Overlay: sandbox balance %s cents on %s, showing the demo story's %s",
            live.current_cents,
            account_id,
            story.current_cents,
        )
        return story.model_copy(update={"account_id": account_id, "currency": live.currency})

    async def list_transactions(
        self,
        subscription_id: str,
        account_id: str,
        start: date,
        end: date,
        max_count: int | None = None,
    ) -> list[Transaction]:
        if account_id != await self._main_live_id(subscription_id):
            return await self.live.list_transactions(
                subscription_id, account_id, start, end, max_count
            )
        txs = await self.story.list_transactions(
            STORY_SUBSCRIPTION, await self._story_main_id(), start, end, max_count
        )
        return [t.model_copy(update={"account_id": account_id}) for t in txs]

    # --- Payments: live -----------------------------------------------------------
    async def initiate_payment(
        self, payment: PaymentRequest, redirect_uri: str
    ) -> PaymentInitiation:
        return await self.live.initiate_payment(payment, redirect_uri)

    async def execute_payment(self, payment_id: str, auth_code: str) -> PaymentResult:
        return await self.live.execute_payment(payment_id, auth_code)

    async def get_payment_status(self, payment_id: str) -> PaymentResult:
        return await self.live.get_payment_status(payment_id)

    async def submit_bulk_payment(
        self, payments: list[PaymentRequest], subscription_id: str | None = None
    ) -> BulkPaymentResult:
        return await self.live.submit_bulk_payment(payments, subscription_id)

    # --- More operations: live, except that the funds check also respects the story balance --
    async def check_funds(
        self, subscription_id: str, account_id: str, amount_cents: int
    ) -> FundsCheck:
        live = await self.live.check_funds(subscription_id, account_id, amount_cents)  # real
        if not live.available or account_id != await self._main_live_id(subscription_id):
            return live
        # The sandbox account holds EUR 50,000; the app shows the story's balance, so the
        # answer must hold for that figure too.
        story = await self.story.get_balance(STORY_SUBSCRIPTION, await self._story_main_id())
        return live.model_copy(
            update={
                "available": story.available_cents >= amount_cents,
                "available_cents": story.available_cents,
            }
        )

    async def list_utility_billers(self, subscription_id: str) -> list[UtilityBiller]:
        return await self.live.list_utility_billers(subscription_id)

    async def create_standing_order(
        self, order: StandingOrderRequest, subscription_id: str
    ) -> StandingOrderResult:
        return await self.live.create_standing_order(order, subscription_id)

    async def submit_group_payment(
        self, payment: GroupPaymentRequest, subscription_id: str
    ) -> GroupPaymentResult:
        return await self.live.submit_group_payment(payment, subscription_id)

    async def cancel_bulk_payment(
        self, subscription_id: str, batch_id: str, payment_ids: list[str]
    ) -> list[str]:
        return await self.live.cancel_bulk_payment(subscription_id, batch_id, payment_ids)

    async def list_loans(self, subscription_id: str) -> list[LoanFacts]:
        return await self.live.list_loans(subscription_id)
