"""Jinius marketplace offers: none from the API.

The Jinius Integrations API (docs/jinius-api-reference.md) covers a seller's own shops and orders,
not a catalogue of other merchants' product listings with prices. So there is nothing to map onto
`Offer`, and outside the demo story Pyxis shows no marketplace offers. The demo story uses the
fictional catalogue (offers/demo.py).
"""

from __future__ import annotations

from app.integrations.offers.base import Offer


class JiniusMarketplaceOffers:
    def catalogue(self) -> list[Offer]:
        return []

    def search(self, query: str, category: str | None, workspace: str | None) -> list[Offer]:
        return []
