"""Jinius marketplace offers (STUB, like JiniusApiClient).

The Jinius marketplace (Bank of Cyprus) has no public supplier API yet. Once the organisers share
it, map their product listings onto `Offer` (prices -> integer cents, `source="jinius"`,
`marketplace="jinius"`) and record working calls in docs/api-notes.md.
"""

from __future__ import annotations

import logging

from app.integrations.offers.base import Offer

log = logging.getLogger(__name__)


class JiniusMarketplaceOffers:
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def catalogue(self) -> list[Offer]:
        log.info("JiniusMarketplaceOffers is a stub: no offers until the Jinius API is shared")
        return []

    def search(self, query: str, category: str | None, workspace: str | None) -> list[Offer]:
        log.info("JiniusMarketplaceOffers is a stub: search(%r) returns nothing", category)
        return []
