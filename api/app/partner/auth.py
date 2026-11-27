"""Partner key auth: header `X-Partner-Key`, one key per partner (docs/partner-api.md).

- missing or unknown key -> 401
- a valid key for another partner (e.g. the Jinius key on /partner/v1/boc) -> 403
Every authenticated request is audited (`actor=partner:<name>`, action `partner.request`).
"""

from __future__ import annotations

import hmac
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db

PARTNERS: tuple[str, ...] = ("boc", "jinius")

# Dev-only defaults (also in .env.example). Used only while MOCK_MODE is on and no key is set.
DEV_KEYS: dict[str, str] = {"boc": "dev-boc-partner-key", "jinius": "dev-jinius-partner-key"}

HEADER = "X-Partner-Key"
key_header = APIKeyHeader(name=HEADER, auto_error=False, scheme_name="PartnerKey")


@dataclass(frozen=True)
class PartnerContext:
    partner: str  # "boc" | "jinius"

    @property
    def actor(self) -> str:
        return f"partner:{self.partner}"


def partner_key(partner: str) -> str:
    """The configured key for a partner ('' = partner API disabled for it)."""
    s = get_settings()
    key = getattr(s, f"partner_{partner}_key", "") or ""
    if not key and s.mock_mode:
        key = DEV_KEYS.get(partner, "")
    return key


def identify(key: str | None) -> str | None:
    """Which partner a key belongs to (constant-time compare), or None."""
    if not key:
        return None
    for p in PARTNERS:
        expected = partner_key(p)
        if expected and hmac.compare_digest(key.encode(), expected.encode()):
            return p
    return None


@cache
def require_partner(partner: str) -> Callable[..., PartnerContext]:
    """FastAPI dependency for one partner's routes. Audits every authenticated request.
    Cached: the same callable per partner, so FastAPI runs it (and audits) once per request."""
    if partner not in PARTNERS:
        raise ValueError(f"unknown partner {partner!r}")

    def dep(
        request: Request,
        db: Annotated[Session, Depends(get_db)],
        key: Annotated[str | None, Depends(key_header)] = None,
    ) -> PartnerContext:
        who = identify(key)
        if who is None:
            raise HTTPException(
                status_code=401,
                detail="Missing or invalid X-Partner-Key",
                headers={"WWW-Authenticate": HEADER},
            )
        if who != partner:
            raise HTTPException(status_code=403, detail=f"This key cannot access {partner}")
        ctx = PartnerContext(partner)
        audit.record(
            db,
            actor=ctx.actor,
            action="partner.request",
            summary=f"{request.method} {request.url.path}",
            details={"method": request.method, "path": request.url.path,
                     "query": dict(request.query_params)},
        )  # fmt: skip
        db.commit()
        return ctx

    return dep
