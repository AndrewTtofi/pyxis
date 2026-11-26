"""Convert BoC API payloads into the normalised types in bank/base.py.

Field names come from the BoC portal samples and the official Postman collection.
Parsing is lenient (casing, missing fields, date formats) because the portal has no schemas.
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.integrations.bank.base import (
    Account,
    Balance,
    Consent,
    ConsentStatus,
    PaymentStatus,
    Transaction,
)

_CONSENT_STATUS = {
    "ACTV": ConsentStatus.ACTIVE,
    "ACTIVE": ConsentStatus.ACTIVE,
    "PENDING": ConsentStatus.PENDING,
    "INPROGRESS": ConsentStatus.PENDING,
    "REVK": ConsentStatus.REVOKED,
    "REVOKED": ConsentStatus.REVOKED,
    "EXPD": ConsentStatus.EXPIRED,
    "EXPIRED": ConsentStatus.EXPIRED,
}


def get_ci(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    """Case-insensitive lookup over several candidate keys."""
    lowered = {k.lower(): v for k, v in data.items()}
    for key in keys:
        if key.lower() in lowered and lowered[key.lower()] is not None:
            return lowered[key.lower()]
    return default


def to_cents(amount: Any) -> int:
    """Decimal euros (number or string, '.' or ',' decimal) -> integer cents."""
    if amount is None or amount == "":
        return 0
    try:
        value = Decimal(str(amount).replace(",", "."))
    except InvalidOperation as e:
        raise ValueError(f"Unparseable amount: {amount!r}") from e
    return int((value * 100).quantize(Decimal("1")))


def from_cents(cents: int) -> float:
    return float(Decimal(cents) / 100)


def parse_date(value: Any) -> date | None:
    """BoC samples use dd/mm/yyyy; also accept ISO dates/datetimes."""
    if not value:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text).date()
    except ValueError as e:
        raise ValueError(f"Unparseable date: {value!r}") from e


def format_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def parse_consent(data: dict[str, Any], fallback_id: str = "") -> Consent:
    status_raw = str(get_ci(data, "status", default="")).upper()
    selected = get_ci(data, "selectedAccounts", default=[]) or []
    return Consent(
        subscription_id=str(get_ci(data, "subscriptionId", default=fallback_id)),
        status=_CONSENT_STATUS.get(status_raw, ConsentStatus.PENDING),
        account_ids=[str(get_ci(a, "accountId")) for a in selected if get_ci(a, "accountId")],
        expires_on=parse_date(
            get_ci(data, "expirationDate")
            or get_ci(get_ci(data, "duration", default={}) or {}, "endDate")
        ),
    )


def parse_account(data: dict[str, Any]) -> Account:
    return Account(
        account_id=str(get_ci(data, "accountId")),
        iban=get_ci(data, "IBAN", "iban"),
        name=get_ci(data, "accountName", "accountAlias", default="") or "",
        type=get_ci(data, "accountType", default="") or "",
        currency=get_ci(data, "currency", default="EUR") or "EUR",
    )


def parse_balance(data: dict[str, Any], account_id: str) -> Balance:
    """Accepts an account object with balances[] (the documented shape)."""
    by_type = {
        str(get_ci(b, "balanceType", default="")).upper(): to_cents(get_ci(b, "amount"))
        for b in get_ci(data, "balances", default=[]) or []
    }
    available = by_type.get("AVAILABLE", by_type.get("CURRENT", 0))
    return Balance(
        account_id=str(get_ci(data, "accountId", default=account_id)),
        available_cents=available,
        current_cents=by_type.get("CURRENT", available),
        currency=get_ci(data, "currency", default="EUR") or "EUR",
    )


def parse_transaction(data: dict[str, Any], account_id: str) -> Transaction:
    amount = get_ci(data, "transactionAmount", default={}) or {}
    cents = abs(to_cents(get_ci(amount, "amount")))
    debit = str(get_ci(data, "dcInd", default="")).upper().startswith("D")
    posting = parse_date(get_ci(data, "postingDate", "valueDate"))
    if posting is None:
        raise ValueError(f"Transaction without a date: {data!r}")
    return Transaction(
        transaction_id=str(get_ci(data, "id", "transactionId", default="")),
        account_id=account_id,
        amount_cents=-cents if debit else cents,
        currency=get_ci(amount, "currency", default="EUR") or "EUR",
        description=get_ci(data, "description", default="") or "",
        posting_date=posting,
        value_date=parse_date(get_ci(data, "valueDate")),
        type=get_ci(data, "transactionType"),
    )


def unwrap_list(payload: Any, *keys: str) -> list[dict[str, Any]]:
    """Responses are sometimes a bare list, sometimes wrapped in an object."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in keys:
            value = get_ci(payload, key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                return [value]
    return []


def first(payload: Any) -> dict[str, Any]:
    """Some endpoints return a one-element list instead of an object."""
    if isinstance(payload, list):
        return payload[0] if payload else {}
    return payload or {}


_PAYMENT_STATUS = {
    "CPLT": PaymentStatus.COMPLETED,
    "COMPLETED": PaymentStatus.COMPLETED,
    "ACSC": PaymentStatus.COMPLETED,
    "RJCT": PaymentStatus.REJECTED,
    "REJECTED": PaymentStatus.REJECTED,
    "PENDING": PaymentStatus.PENDING,
    "PDNG": PaymentStatus.PENDING,
    "AUTHORIZATION NEEDED": PaymentStatus.AUTHORIZATION_NEEDED,
    "AUTHORIZATION_NEEDED": PaymentStatus.AUTHORIZATION_NEEDED,
}


def payment_status(code: str, default: str = "pending") -> PaymentStatus:
    return _PAYMENT_STATUS.get(code.strip().upper(), PaymentStatus(default))
