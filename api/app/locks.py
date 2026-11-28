"""Serialise requests that move money for the same item (docs/security.md, finding A2).

A double tap, a retry or two browser tabs can send the same "pay" request twice at once. Each
endpoint checks "already paid?" and then calls the bank, so without a lock both requests can pass
the check and pay twice. `hold(db, key)` takes a Postgres transaction-level advisory lock for the
key; while one request holds it, a second request for the same key gets a 409 at once ("already
being sent"). It does not wait: the endpoints are async and run their database calls on the event
loop, so a blocking wait would stall the very request it waits for.

The lock ends with the transaction, so take it after any commit in the endpoint and before the
idempotency check; nothing between the check and the final commit may commit.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.funds import LocalizedError


def hold(db: Session, key: str) -> None:
    """Hold `key` until this transaction ends, or raise a 409 if another request holds it."""
    got = db.execute(
        text("SELECT pg_try_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": key}
    ).scalar()
    if not got:
        raise LocalizedError(
            409,
            "This is already being sent. Wait a moment and refresh.",
            "Αυτό στέλνεται ήδη. Περιμένετε λίγο και ανανεώστε.",
            "in_progress",
        )
