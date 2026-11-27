"""B3 "Can I cover it?": a funds check before any payment Pyxis sends.

Two questions, both must pass:
1. **The bank:** can the paying account cover the amount right now? In the BoC sandbox this is
   the bank's own check, `POST /v1/payments/fundAvailability` (verified live 2026-11-27: 200 =
   yes, HTTP 400 errorCode 011 = no). Offline it is the account's available balance.
2. **The forecast** (business payments): on the day the money leaves, and the week after, does
   the projected balance stay at or above zero once this payment is counted? Payments already in
   the forecast (supplier bills, payroll, utilities on their due date) are not counted twice.

A failed check raises `FundsError` (HTTP 409) with the reason in English and Greek, and nothing
is sent to the bank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from app.agents.text import day, eur
from app.forecast.engine import Forecast
from app.integrations.bank.base import BankClient, UnsupportedOperation

WATCH_DAYS = 7  # how long after the payment date the projected balance must stay >= 0


class LocalizedError(Exception):
    """An HTTP error with an English and a Greek message (main.py turns it into
    `{"detail": en, "detail_el": el, "code": code}`)."""

    def __init__(self, status_code: int, en: str, el: str, code: str = "error") -> None:
        super().__init__(en)
        self.status_code, self.en, self.el, self.code = status_code, en, el, code


class FundsError(LocalizedError):
    def __init__(self, en: str, el: str, check: dict[str, Any]) -> None:
        super().__init__(409, en, el, "insufficient_funds")
        self.check = check


@dataclass
class Payment:
    amount_cents: int
    on_date: date
    in_forecast: bool = False  # already one of the forecast's events on that date


async def bank_check(
    bank: BankClient, subscription_id: str, account_id: str, amount_cents: int
) -> dict[str, Any]:
    try:
        r = await bank.check_funds(subscription_id, account_id, amount_cents)
    except UnsupportedOperation:
        return {"available": True, "source": "none"}
    return r.model_dump()


def forecast_check(fc: Forecast, payments: list[Payment]) -> dict[str, Any] | None:
    """The first day the projected balance would fall below zero because of these payments
    (within WATCH_DAYS of each payment), or None if it never does."""
    if not payments:
        return None
    by_day = {
        (p["date"] if isinstance(p["date"], date) else date.fromisoformat(str(p["date"]))): p[
            "balance_cents"
        ]
        for p in fc.points
    }
    extra = sorted((p for p in payments if not p.in_forecast), key=lambda p: p.on_date)
    first = min(p.on_date for p in payments)
    last = max(p.on_date for p in payments) + timedelta(days=WATCH_DAYS)
    for d in sorted(by_day):
        if d < first or d > last:
            continue
        balance = by_day[d] - sum(p.amount_cents for p in extra if p.on_date <= d)
        if balance < 0:
            return {"date": d.isoformat(), "balance_cents": balance}
    return None


async def guard(
    bank: BankClient,
    subscription_id: str,
    account_id: str,
    payments: list[Payment],
    forecast: Forecast | None = None,
    what: str = "this payment",
    what_el: str = "αυτή την πληρωμή",  # accusative: "δεν καλύπτει αυτή την πληρωμή"
) -> dict[str, Any]:
    """Run both checks; raise FundsError if either fails. Returns the check for the audit log."""
    total = sum(p.amount_cents for p in payments)
    # The bank is asked about what leaves first (today or the earliest date): the whole amount.
    bank_result = await bank_check(bank, subscription_id, account_id, total)
    out: dict[str, Any] = {"amount_cents": total, "bank": bank_result, "forecast": None}
    if not bank_result.get("available", True):
        have = bank_result.get("available_cents")
        have_en = f" (available: {eur(have)})" if have is not None else ""
        have_el = f" (διαθέσιμα: {eur(have, 'el')})" if have is not None else ""
        by_bank = bank_result.get("source") == "bank"
        raise FundsError(
            f"Not sent: the account can't cover {what} of {eur(total)} right now{have_en}."
            + (" Bank of Cyprus checked the account before sending." if by_bank else ""),
            f"Δεν στάλθηκε: ο λογαριασμός δεν καλύπτει {what_el} των {eur(total, 'el')} "
            f"αυτή τη στιγμή{have_el}."
            + (" Η Τράπεζα Κύπρου έλεγξε τον λογαριασμό πριν την αποστολή." if by_bank else ""),
            out,
        )
    if forecast is not None:
        short = forecast_check(forecast, payments)
        out["forecast"] = short or {"ok": True}
        if short:
            when = date.fromisoformat(short["date"])
            raise FundsError(
                f"Not sent: after {what} of {eur(total)} your balance would drop to "
                f"{eur(short['balance_cents'])} on {day(when)}. Move the date or bring money in "
                f"first.",
                f"Δεν στάλθηκε: μετά από {what_el} των {eur(total, 'el')} το υπόλοιπό σας θα "
                f"έπεφτε στα {eur(short['balance_cents'], 'el')} στις {day(when, 'el')}. Αλλάξτε "
                f"την ημερομηνία ή φέρτε πρώτα χρήματα.",
                out,
            )
    return out
