"""Outgoing partner webhooks, signed with HMAC-SHA256 over the raw body using the partner key.

Headers: `X-Pyxis-Event: <event>`, `X-Pyxis-Signature: sha256=<hex>`, `X-Pyxis-Delivery: <id>`.
The signed body carries a unique `id` and `sent_at` (UTC), so a receiver can reject a replayed
delivery: drop an `id` it has seen, or a `sent_at` older than a few minutes. Delivery is best effort
(one try, 5 s timeout, no redirects), runs after the response (BackgroundTasks) and is audited
either way. With no key for the partner nothing is sent (an unsigned webhook can't be trusted).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import BackgroundTasks

from app import audit
from app.config import get_settings
from app.db import SessionLocal
from app.partner.auth import partner_key

SIGNATURE_HEADER = "X-Pyxis-Signature"
EVENT_HEADER = "X-Pyxis-Event"
DELIVERY_HEADER = "X-Pyxis-Delivery"


def sign(body: bytes, key: str) -> str:
    """`sha256=<hex>` HMAC of the body with the partner key."""
    return "sha256=" + hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


def verify(body: bytes, key: str, signature: str) -> bool:
    """What a partner runs on receipt (constant-time)."""
    return hmac.compare_digest(sign(body, key), signature or "")


def encode(
    event: str, payload: dict[str, Any], *, delivery_id: str | None = None,
    sent_at: str | None = None,
) -> bytes:  # fmt: skip
    """The exact bytes that are signed and sent: event, data, a unique id and the send time."""
    body = {
        "event": event,
        "data": payload,
        "id": delivery_id or uuid.uuid4().hex,
        "sent_at": sent_at or datetime.now(UTC).isoformat(timespec="seconds"),
    }
    return json.dumps(body, separators=(",", ":"), sort_keys=True, default=str).encode()


def webhook_url(partner: str) -> str:
    return getattr(get_settings(), f"partner_{partner}_webhook_url", "") or ""


def deliver(partner: str, event: str, payload: dict[str, Any]) -> dict[str, Any]:
    """POST the event now. Returns {sent, status?, error?}; never raises. Audited."""
    url = webhook_url(partner)
    if not url:
        return {"sent": False, "reason": "no webhook url"}
    key = partner_key(partner)
    if not key:
        return {"sent": False, "reason": "no partner key to sign with"}
    delivery_id = uuid.uuid4().hex
    body = encode(event, payload, delivery_id=delivery_id)
    headers = {
        "Content-Type": "application/json",
        EVENT_HEADER: event,
        DELIVERY_HEADER: delivery_id,
        SIGNATURE_HEADER: sign(body, key),
    }
    result: dict[str, Any]
    try:
        r = httpx.post(url, content=body, headers=headers, timeout=5.0, follow_redirects=False)
        result = {"sent": r.is_success, "status": r.status_code}
    except httpx.HTTPError as e:
        result = {"sent": False, "error": type(e).__name__}
    with SessionLocal() as db:
        audit.record(db, actor="system", action="partner.webhook",
                     summary=f"Webhook {event} to {partner}: {result}",
                     details={"partner": partner, "event": event, **result})  # fmt: skip
        db.commit()
    return result


def schedule(tasks: BackgroundTasks, partner: str, event: str, payload: dict[str, Any]) -> bool:
    """Queue a delivery after the response if a URL is configured. True if queued."""
    if not webhook_url(partner):
        return False
    tasks.add_task(deliver, partner, event, payload)
    return True
