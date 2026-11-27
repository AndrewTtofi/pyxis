"""The demo catalogue (api/data/offers_catalogue.json): fictional suppliers, invented prices.
Used when MOCK_MODE=true. The UI always labels it "Demo catalogue"."""

from __future__ import annotations

from functools import lru_cache

from app.data import load_data
from app.integrations.offers.base import Offer, fits_workspace

CATALOGUE_FILE = "offers_catalogue.json"


@lru_cache
def _offers() -> tuple[Offer, ...]:
    return tuple(Offer(**o) for o in load_data(CATALOGUE_FILE)["offers"])


def _fold(text: str) -> str:
    from app.assistant.intents import normalise  # accent/case folding shared with the assistant

    return normalise(text)


class DemoCatalogueOffers:
    def catalogue(self) -> list[Offer]:
        return list(_offers())

    def search(self, query: str, category: str | None, workspace: str | None) -> list[Offer]:
        pool = [o for o in _offers() if fits_workspace(o, workspace)]
        if category:
            return [o for o in pool if o.category == category]
        words = [w for w in _fold(query).split() if len(w) >= 3]
        if not words:
            return []
        out = []
        for o in pool:
            hay = _fold(f"{o.product} {o.product_el} {o.supplier} {o.category}")
            if all(w in hay for w in words):
                out.append(o)
        return out
