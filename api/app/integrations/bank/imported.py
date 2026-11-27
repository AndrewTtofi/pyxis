"""A read-only bank backed by an uploaded statement (table `imported_transaction`).

Accounts and balances come from the workspace's entry in `data_source_state`; transactions from
the table. Consent is implicit (the user uploaded the file) and payments are refused: an imported
statement can't move money. Contract: docs/own-data.md.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.bank.base import (
    Account,
    Balance,
    BankClient,
    BulkPaymentResult,
    Consent,
    ConsentRequest,
    ConsentStatus,
    PaymentInitiation,
    PaymentRequest,
    PaymentResult,
    Transaction,
)
from app.integrations.bank.boc_sandbox import BankApiError
from app.models import ImportedTransaction

IMPORT_SUBSCRIPTION = "import"
_NO_PAYMENTS = "Payments need a live bank connection; this data comes from an uploaded statement."


def _type(kind: str) -> str:
    return {"savings": "SAVINGS", "card": "CARD"}.get(kind, "CURRENT")


class ImportedBankClient(BankClient):
    def __init__(self, db: Session, workspace: str, ws_state: dict[str, Any]) -> None:
        self.db = db
        self.workspace = workspace
        self.accounts: dict[str, dict[str, Any]] = ws_state.get("accounts") or {}

    # --- Consent: implicit ---------------------------------------------------------------
    async def create_consent(self, redirect_uri: str, state: str = "") -> ConsentRequest:
        raise BankApiError("IMPORT", "statement", 409, _NO_PAYMENTS)

    async def complete_consent(self, subscription_id: str, auth_code: str) -> Consent:
        raise BankApiError("IMPORT", "statement", 409, _NO_PAYMENTS)

    async def get_consent(self, subscription_id: str) -> Consent:
        return Consent(
            subscription_id=IMPORT_SUBSCRIPTION,
            status=ConsentStatus.ACTIVE,
            account_ids=list(self.accounts),
        )

    async def revoke_consent(self, subscription_id: str) -> None:
        return None

    # --- Account information --------------------------------------------------------------
    async def list_accounts(self, subscription_id: str) -> list[Account]:
        rows = [
            Account(
                account_id=acc_id,
                iban=a.get("iban") or None,
                name=a.get("name") or acc_id,
                type=_type(a.get("kind", "current")),
                currency=a.get("currency", "EUR"),
            )
            for acc_id, a in self.accounts.items()
        ]
        # The forecast picks the first CURRENT account: put current accounts first.
        rows.sort(key=lambda a: a.type != "CURRENT")
        return rows

    async def get_balance(self, subscription_id: str, account_id: str) -> Balance:
        a = self.accounts.get(account_id)
        if a is None:
            raise BankApiError("IMPORT", "statement", 404, "Unknown account")
        cents = int(a.get("balance_cents") or 0)
        return Balance(
            account_id=account_id,
            available_cents=cents,
            current_cents=cents,
            currency=a.get("currency", "EUR"),
        )

    async def list_transactions(
        self,
        subscription_id: str,
        account_id: str,
        start: date,
        end: date,
        max_count: int | None = None,
    ) -> list[Transaction]:
        stmt = (
            select(ImportedTransaction)
            .where(
                ImportedTransaction.workspace == self.workspace,
                ImportedTransaction.account == account_id,
                ImportedTransaction.on_date >= start,
                ImportedTransaction.on_date <= end,
            )
            .order_by(ImportedTransaction.on_date.desc(), ImportedTransaction.seq.desc())
        )
        if max_count:
            stmt = stmt.limit(max_count)
        return [
            Transaction(
                transaction_id=f"imp-{r.id}",
                account_id=r.account,
                amount_cents=r.amount_cents,
                currency=r.currency,
                description=r.description,
                posting_date=r.on_date,
                type="IMPORTED",
                category=r.category,
            )
            for r in self.db.scalars(stmt)
        ]

    # --- Payments: not possible from a statement ------------------------------------------
    async def initiate_payment(
        self, payment: PaymentRequest, redirect_uri: str
    ) -> PaymentInitiation:
        raise BankApiError("IMPORT", "statement", 409, _NO_PAYMENTS)

    async def execute_payment(self, payment_id: str, auth_code: str) -> PaymentResult:
        raise BankApiError("IMPORT", "statement", 409, _NO_PAYMENTS)

    async def get_payment_status(self, payment_id: str) -> PaymentResult:
        raise BankApiError("IMPORT", "statement", 404, _NO_PAYMENTS)

    async def submit_bulk_payment(
        self, payments: list[PaymentRequest], subscription_id: str | None = None
    ) -> BulkPaymentResult:
        raise BankApiError("IMPORT", "statement", 409, _NO_PAYMENTS)
