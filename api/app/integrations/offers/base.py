"""Offers integration interface.

There is no public live price API for wholesale goods in Cyprus (checked 2026-11-27): e-kalathi
publishes supermarket prices without an API, and the Jinius marketplace has no public supplier
API yet. So the demo uses a fictional catalogue (`DemoCatalogueOffers`) and the real connection
(`JiniusMarketplaceOffers`) is a stub until the organisers share the Jinius API.
Money is integer cents (EUR).
"""

from __future__ import annotations

from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

Workspace = Literal["business", "personal", "both"]


class Offer(BaseModel):
    id: str
    supplier: str
    supplier_city: str = ""
    category: str
    product: str
    product_el: str
    unit: str
    unit_el: str
    unit_price_cents: int
    quality: dict[str, Any] = Field(default_factory=dict)
    delivery_days: int = 0
    min_order_units: int = 1
    rating: float = 0.0
    workspace: Workspace = "both"
    source: Literal["demo", "jinius"] = "demo"
    # Business suppliers are presented as listed on the Jinius marketplace.
    marketplace: Literal["jinius"] | None = None


def fits_workspace(offer: Offer, workspace: str | None) -> bool:
    return workspace in (None, "both") or offer.workspace in ("both", workspace)


class OffersProvider(Protocol):
    def search(self, query: str, category: str | None, workspace: str | None) -> list[Offer]:
        """Offers matching a category (when known) or the free-text query."""
        ...

    def catalogue(self) -> list[Offer]:
        """Every offer the provider knows."""
        ...
