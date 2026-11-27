"""Bank integration interface and the normalised types it returns.

Money is always integer cents (`amount_cents`) plus an ISO 4217 currency code.
Implementations translate provider-specific formats (dd/mm/yyyy dates, decimal amounts, ...)
into these types so callers never see them.
"""

from abc import ABC, abstractmethod
from datetime import date
from enum import StrEnum

from pydantic import BaseModel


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


class BankClient(ABC):
    """Account information (read) and payment initiation (write) against one bank.

    Consent and payment approval both need the end user in a browser:
    the client returns an `authorize_url`, the app redirects the user there,
    and the bank redirects back to our redirect URI with `?code=...`, which the
    app passes to `complete_consent` / `execute_payment`.
    """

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
