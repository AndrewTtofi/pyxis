"""The "buy smarter" lever: the yearly saving from GET /offers/savings?workspace=business.

That endpoint lives in another feature (`app.routers.offers`). It is called in-process through the
ASGI app, so this module depends only on its documented JSON (docs/offers-api.md), not on its
internals. If the module isn't there or the call fails, the lever counts as 0, with a note.
"""

from __future__ import annotations

import importlib.util
import logging

import httpx

from app.growth.plan import OVEN_SERVICE_SUPPLIER, SupplierSavings

log = logging.getLogger(__name__)

UNAVAILABLE = SupplierSavings(available=False, year_cents=0)


def _offers_module_present() -> bool:
    try:
        return importlib.util.find_spec("app.routers.offers") is not None
    except (ImportError, ValueError):
        return False


async def supplier_savings(exclude_oven_service: bool) -> SupplierSavings:
    if not _offers_module_present():
        return UNAVAILABLE
    try:
        from app.main import app  # noqa: PLC0415  (imported lazily: main imports this router)

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://internal") as client:
            res = await client.get("/offers/savings", params={"workspace": "business"}, timeout=10)
        if res.status_code != 200:
            return UNAVAILABLE
        items = [i for i in res.json().get("items", []) if i.get("status", "open") != "dismissed"]
    except Exception:  # noqa: BLE001  (a missing or broken neighbour must not break this page)
        log.warning("offers savings unavailable for the growth plan", exc_info=True)
        return UNAVAILABLE

    def is_oven(item: dict) -> bool:
        current = item.get("current") or {}
        return OVEN_SERVICE_SUPPLIER.lower() in str(current.get("supplier", "")).lower() or str(
            item.get("category", "")
        ).lower() in ("oven", "oven_service", "maintenance")

    kept, oven = [], 0
    for item in items:
        cents = int(item.get("saving_year_cents") or 0)
        if exclude_oven_service and is_oven(item):
            oven += cents  # the new oven ends these bills; don't count the saving twice
        else:
            kept.append(cents)
    return SupplierSavings(
        available=True, year_cents=sum(kept), items=len(kept), excluded_oven_cents=oven
    )
