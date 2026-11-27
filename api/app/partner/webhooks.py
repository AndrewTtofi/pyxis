"""Outgoing partner webhooks, signed with HMAC-SHA256 over the raw body using the partner key.

Headers: `X-Pyxis-Event: <event>`, `X-Pyxis-Signature: sha256=<hex>`. Delivery is best effort
(one try, 5 s timeout), runs after the response (BackgroundTasks) and is audited either way.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx
from fastapi import BackgroundTasks

from app import audit
from app.config import get_settings
from app.db import SessionLocal
from app.partner.auth import partner_key

SIGNATURE_HEADER = "X-Pyxis-Signature"
EVENT_HEADER = "X-Pyxis-Event"


def sign(body: bytes, key: str) -> str:
    """`sha256=<hex>` HMAC of the body with the partner key."""
    return "sha256=" + hmac.new(key.encode(), body, hashlib.sha256).hexdigest()


def verify(body: bytes, key: str, signature: str) -> bool:
    """What a partner runs on receipt (constant-time)."""
    return hmac.compare_digest(sign(body, key), signature or "")


def encode(event: str, payload: dict[str, Any]) -> bytes:
    """The exact bytes that are signed and sent."""
    return json.dumps({"event": event, "data": payload}, separators=(",", ":"),
                      sort_keys=True, default=str).encode()  # fmt: skip


def webhook_url(partner: str) -> str:
    return getattr(get_settings(), f"partner_{partner}_webhook_url", "") or ""


def deliver(partner: str, event: str, payload: dict[str, Any]) -> dict[str, Any]:
    """POST the event now. Returns {sent, status?, error?}; never raises. Audited."""
    url = webhook_url(partner)
    if not url:
        return {"sent": False, "reason": "no webhook url"}
    body = encode(event, payload)
    headers = {
        "Content-Type": "application/json",
        EVENT_HEADER: event,
        SIGNATURE_HEADER: sign(body, partner_key(partner)),
    }
    result: dict[str, Any]
    try:
        r = httpx.post(url, content=body, headers=headers, timeout=5.0)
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
