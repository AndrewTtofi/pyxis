"""Single place that decides which clients serve a request.

The business workspace's data source (`app/sources.py`, docs/own-data.md) picks the client:
demo -> mocks, boc -> the BoC sandbox client, import -> the uploaded statement. With no source
chosen, MOCK_MODE decides (true -> demo, false -> boc), exactly as before.

Use as FastAPI dependencies, e.g. `bank: BankClient = Depends(get_bank_client)`.
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BocSandboxClient
from app.integrations.bank.imported import ImportedBankClient
from app.integrations.bank.mock import MockBankClient
from app.integrations.jinius.api_client import JiniusApiClient
from app.integrations.jinius.base import JiniusClient
from app.integrations.jinius.empty import EmptyJiniusClient
from app.integrations.jinius.mock import MockJiniusClient
from app.integrations.offers.base import OffersProvider
from app.integrations.offers.demo import DemoCatalogueOffers
from app.integrations.offers.jinius import JiniusMarketplaceOffers


def build_bank_client(settings: Settings, source: str | None = None) -> BankClient:
    source = source or ("demo" if settings.mock_mode else "boc")
    if source == "demo":
        return MockBankClient(today=settings.today())
    return BocSandboxClient(
        base_url=settings.boc_api_base_url,
        client_id=settings.boc_client_id,
        client_secret=settings.boc_client_secret,
        redirect_uri=settings.boc_redirect_uri,
        sign_url=settings.boc_sign_url,
        origin_user_id=settings.boc_origin_user_id,
    )


def build_jinius_client(settings: Settings, source: str | None = None) -> JiniusClient:
    source = source or ("demo" if settings.mock_mode else "boc")
    if source == "demo":
        return MockJiniusClient(today=settings.today())
    if source == "import" and not (settings.jinius_api_key and settings.jinius_api_base_url):
        return EmptyJiniusClient()
    return JiniusApiClient(base_url=settings.jinius_api_base_url, api_key=settings.jinius_api_key)


def build_offers_provider(settings: Settings) -> OffersProvider:
    if settings.mock_mode:
        return DemoCatalogueOffers()
    return JiniusMarketplaceOffers(
        base_url=settings.jinius_api_base_url, api_key=settings.jinius_api_key
    )


# Cached per source so mocks keep their in-memory state (consents, payments) across requests.
@lru_cache
def _bank_for(source: str) -> BankClient:
    return build_bank_client(get_settings(), source)


@lru_cache
def _jinius_for(source: str) -> JiniusClient:
    return build_jinius_client(get_settings(), source)


def get_bank_client(db: Annotated[Session, Depends(get_db)]) -> BankClient:
    """The business workspace's bank, per request (reads the data source row)."""
    from app import sources

    ws = sources.workspace_state(db, "business")
    if ws["source"] == "import":
        return ImportedBankClient(db, "business", ws)
    return _bank_for(ws["source"])


def get_jinius_client(db: Annotated[Session, Depends(get_db)]) -> JiniusClient:
    from app import sources

    return _jinius_for(sources.source_for(db, "business"))


def _clear_bank() -> None:
    _bank_for.cache_clear()


def _clear_jinius() -> None:
    _jinius_for.cache_clear()


# Tests and the demo reset drop the cached mocks with `get_bank_client.cache_clear()`.
get_bank_client.cache_clear = _clear_bank  # type: ignore[attr-defined]
get_jinius_client.cache_clear = _clear_jinius  # type: ignore[attr-defined]


@lru_cache
def get_offers_provider() -> OffersProvider:
    return build_offers_provider(get_settings())
