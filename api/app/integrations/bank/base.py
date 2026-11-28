"""Bank integration interface and the normalised types it returns.

Money is always integer cents (`amount_cents`) plus an ISO 4217 currency code.
Implementations translate provider-specific formats (dd/mm/yyyy dates, decimal amounts, ...)
into these types so callers never see them.
"""

from abc import ABC, abstractmethod
from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel

from app.metrics import MeteredClient


class ConsentStatus(StrEnum):
    PENDING = "pending"  # created, waiting for the user to approve at the bank
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    AUTHORIZATION_NEEDED = "authorization_needed"
    COMPLETED = "completed"
    REJECTED = "rejected"


class ConsentRequest(BaseModel):
    """A consent waiting for the user. Send the user's browser to `authorize_url`."""

    subscription_id: str
    authorize_url: str


class Consent(BaseModel):
    subscription_id: str
    status: ConsentStatus
    account_ids: list[str]
    expires_on: date | None = None


class Account(BaseModel):
    account_id: str
    iban: str | None = None
    name: str
    type: str
    currency: str


class Balance(BaseModel):
    account_id: str
    available_cents: int
    current_cents: int
    currency: str


class Transaction(BaseModel):
    transaction_id: str
    account_id: str
    amount_cents: int  # signed: negative = money out
    currency: str
    description: str
    posting_date: date
    value_date: date | None = None
    type: str | None = None
    # Set by the statement importer (a forecast category); None for live bank data.
    category: str | None = None


class PaymentRequest(BaseModel):
    """One credit transfer. `debtor_account_id` may be omitted for single payments,
    in which case the user picks the account on the bank's approval page."""

    debtor_account_id: str | None = None
    creditor_name: str
    creditor_account_id: str  # account number or IBAN
    creditor_bank_id: str | None = None  # BIC / bank code, if not a BoC account
    amount_cents: int
    currency: str = "EUR"
    reference: str
    execution_date: date | None = None  # bulk payments: requested execution date
    end_to_end_id: str | None = None
    # A utility bill (B2B mass payment row): the biller's code; `creditor_account_id` is then
    # the bill number (verified live 2026-11-27, docs/api-notes.md)
    company_code: str | None = None


class PaymentInitiation(BaseModel):
    """A payment waiting for the user. Send the user's browser to `authorize_url`."""

    payment_id: str
    authorize_url: str
    charges_cents: int = 0


class PaymentResult(BaseModel):
    payment_id: str
    status: PaymentStatus
    bank_reference: str | None = None


class BulkPaymentResult(BaseModel):
    batch_id: str
    status: PaymentStatus
    payment_count: int
    total_cents: int = 0
    bank_reference: str | None = None
    raw_status: str | None = None
    # From GET /v1/massPayments?filename=... (BoC): the bank's id per payment and validation
    payment_ids: list[str] = []
    valid_count: int | None = None
    invalid_count: int = 0


Frequency = Literal[
    "DAILY", "WEEKLY", "FORTNIGHTLY", "MONTHLY", "QUARTERLY", "SEMI_ANNUALLY", "ANNUALLY"
]


class UnsupportedOperation(RuntimeError):
    """The data source can't do this (e.g. an uploaded statement can't move money)."""


class StandingOrderRequest(BaseModel):
    """A recurring transfer. Account ids may be omitted: the consent's current account pays
    and its savings account receives (a savings goal)."""

    debtor_account_id: str | None = None
    creditor_account_id: str | None = None
    creditor_name: str
    amount_cents: int
    currency: str = "EUR"
    frequency: Frequency = "MONTHLY"
    start_date: date
    last_date: date
    description: str
    reference: str


class StandingOrderResult(BaseModel):
    order_id: str
    reference: str
    status: PaymentStatus
    raw_status: str | None = None
    # BoC answers authCodeNeeded: the owner confirms the order in 1bank before it runs
    authorization_needed: bool = False
    debtor_account_id: str | None = None
    creditor_account_id: str | None = None


class UtilityBiller(BaseModel):
    code: str
    name: str
    amount_check_digit: bool = False
    account_check_digit: bool = False


class FundsCheck(BaseModel):
    """ "Can this account cover X?" `source` says who answered: the bank's own funds check
    ("bank", POST /v1/payments/fundAvailability) or the account balance ("balance")."""

    account_id: str
    amount_cents: int
    available: bool
    source: Literal["bank", "balance"]
    available_cents: int | None = None


class GroupPaymentLine(BaseModel):
    name: str
    iban: str
    bic: str | None = None
    amount_cents: int
    description: str = ""


class GroupPaymentRequest(BaseModel):
    """Payroll or a group payment: one debit on the statement, many credits."""

    debtor_account_id: str
    kind: Literal["PAYROLL", "GROUP_PAYMENT"] = "PAYROLL"
    execution_date: date
    company_id: str
    company_name: str
    reference: str
    lines: list[GroupPaymentLine]


class GroupPaymentResult(BaseModel):
    payment_id: str
    status: PaymentStatus
    raw_status: str | None = None
    bank_reference: str | None = None
    count: int
    total_cents: int


class LoanFacts(BaseModel):
    """A loan account's schedule, as the bank reports it on the account (B7)."""

    account_id: str
    name: str
    currency: str = "EUR"
    balance_cents: int | None = None
    interest_rate_pct: float | None = None
    next_payment_date: date | None = None
    last_payment_date: date | None = None
    maturity_date: date | None = None
    remaining_installments: int | None = None


class BankClient(MeteredClient, ABC):
    """Account information (read) and payment initiation (write) against one bank.

    Consent and payment approval both need the end user in a browser:
    the client returns an `authorize_url`, the app redirects the user there,
    and the bank redirects back to our redirect URI with `?code=...`, which the
    app passes to `complete_consent` / `execute_payment`.
    """

    metrics_provider = "boc"

    # --- Consent (account information) ------------------------------------
    @abstractmethod
    async def create_consent(self, redirect_uri: str, state: str = "") -> ConsentRequest: ...

    @abstractmethod
    async def complete_consent(self, subscription_id: str, auth_code: str) -> Consent: ...

    @abstractmethod
    async def get_consent(self, subscription_id: str) -> Consent: ...

    @abstractmethod
    async def revoke_consent(self, subscription_id: str) -> None: ...

    # --- Account information ----------------------------------------------
    @abstractmethod
    async def list_accounts(self, subscription_id: str) -> list[Account]: ...

    @abstractmethod
    async def get_balance(self, subscription_id: str, account_id: str) -> Balance: ...

    @abstractmethod
    async def list_transactions(
        self,
        subscription_id: str,
        account_id: str,
        start: date,
        end: date,
        max_count: int | None = None,
    ) -> list[Transaction]: ...

    # --- Payments -----------------------------------------------------------
    @abstractmethod
    async def initiate_payment(
        self, payment: PaymentRequest, redirect_uri: str
    ) -> PaymentInitiation: ...

    @abstractmethod
    async def execute_payment(self, payment_id: str, auth_code: str) -> PaymentResult: ...

    @abstractmethod
    async def get_payment_status(self, payment_id: str) -> PaymentResult: ...

    @abstractmethod
    async def submit_bulk_payment(
        self, payments: list[PaymentRequest], subscription_id: str | None = None
    ) -> BulkPaymentResult: ...

    # --- Further operations (B1-B7, docs/ideas.md). Defaults: the balance answers the funds
    # check; operations a source can't do raise UnsupportedOperation. ---------------------
    async def check_funds(
        self, subscription_id: str, account_id: str, amount_cents: int
    ) -> FundsCheck:
        bal = await self.get_balance(subscription_id, account_id)
        return FundsCheck(
            account_id=account_id,
            amount_cents=amount_cents,
            available=bal.available_cents >= amount_cents,
            source="balance",
            available_cents=bal.available_cents,
        )

    async def list_utility_billers(self, subscription_id: str) -> list[UtilityBiller]:
        raise UnsupportedOperation("Bill payments need a bank connection")

    async def pay_utility_bill(
        self, payment: PaymentRequest, subscription_id: str | None = None
    ) -> BulkPaymentResult:
        """A utility bill as a one-row B2B mass payment (`company_code` + bill number)."""
        if not payment.company_code:
            raise ValueError("A utility bill needs the biller's company code")
        return await self.submit_bulk_payment([payment], subscription_id)

    async def create_standing_order(
        self, order: StandingOrderRequest, subscription_id: str
    ) -> StandingOrderResult:
        raise UnsupportedOperation("Standing orders need a bank connection")

    async def submit_group_payment(
        self, payment: GroupPaymentRequest, subscription_id: str
    ) -> GroupPaymentResult:
        raise UnsupportedOperation("Payroll payments need a bank connection")

    async def cancel_bulk_payment(
        self, subscription_id: str, batch_id: str, payment_ids: list[str]
    ) -> list[str]:
        """Cancel a pending B2B batch; returns the ids cancelled."""
        raise UnsupportedOperation("Cancelling a payment needs a bank connection")

    async def list_loans(self, subscription_id: str) -> list[LoanFacts]:
        return []
