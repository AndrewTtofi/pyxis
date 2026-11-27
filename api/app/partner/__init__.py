"""Shared partner-API foundation (docs/partner-api.md): key auth, audit, the queue, webhooks.

Usage in a partner router:

    from app.partner import PartnerContext, partner_router, require_partner

    router = partner_router("boc")            # prefix /partner/v1/boc, tag "Partner API", key auth

    @router.get("/applications")
    def list_apps(ctx: Annotated[PartnerContext, Depends(require_partner("boc"))], db: DbDep): ...
"""

from typing import Any

from fastapi import APIRouter, Depends

from app.partner.auth import (
    DEV_KEYS,
    HEADER,
    PARTNERS,
    PartnerContext,
    identify,
    partner_key,
    require_partner,
)

PARTNER_TAG = "Partner API"
PARTNER_TAG_META: dict[str, Any] = {
    "name": PARTNER_TAG,
    "description": "For Bank of Cyprus and Jinius systems. Header `X-Partner-Key` (one key per "
    "partner). Every call is audited as `partner:<name>`. See docs/partner-api.md.",
}


def partner_router(partner: str) -> APIRouter:
    """An APIRouter at /partner/v1/<partner>, tagged "Partner API", that rejects any request
    without that partner's key (401 missing/unknown, 403 another partner's key) and audits every
    authenticated request. Handlers that need the context add
    `ctx: Annotated[PartnerContext, Depends(require_partner(partner))]` (FastAPI caches it per
    request, so it is not audited twice)."""
    return APIRouter(
        prefix=f"/partner/v1/{partner}",
        tags=[PARTNER_TAG],
        dependencies=[Depends(require_partner(partner))],
    )


__all__ = [
    "DEV_KEYS",
    "HEADER",
    "PARTNERS",
    "PARTNER_TAG",
    "PARTNER_TAG_META",
    "PartnerContext",
    "identify",
    "partner_key",
    "partner_router",
    "require_partner",
]
