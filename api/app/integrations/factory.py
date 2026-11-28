"""Single place that decides which clients serve a request.

The business workspace's data source (`app/sources.py`, docs/own-data.md) picks the client:
demo -> mocks, boc -> the BoC sandbox client, import -> the uploaded statement. With no source
chosen, MOCK_MODE decides (true -> demo, false -> boc), exactly as before. With
BOC_STORY=overlay the boc client is wrapped so the demo scenario's history, invoices and bills
sit on the real sandbox account (app/integrations/bank/overlay.py).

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
from app.integrations.bank.overlay import OverlayBankClient
from app.integrations.jcc import service as jcc_service
from app.integrations.jcc.base import JccGateway
from app.integrations.jinius.api_client import JiniusApiClient
from app.integrations.jinius.base import JiniusClient
from app.integrations.jinius.composite import LiveJiniusClient, OverlayJiniusClient
from app.integrations.jinius.empty import EmptyJiniusClient
from app.integrations.jinius.mock import MockJiniusClient
from app.integrations.offers.base import OffersProvider
from app.integrations.offers.demo import DemoCatalogueOffers
from app.integrations.offers.jinius import JiniusMarketplaceOffers


def build_bank_client(settings: Settings, source: str | None = None) -> BankClient:
    source = source or ("demo" if settings.mock_mode else "boc")
    if source == "demo":
        return MockBankClient(today=settings.today())
    live = BocSandboxClient(
        base_url=settings.boc_api_base_url,
        client_id=settings.boc_client_id,
        client_secret=settings.boc_client_secret,
        redirect_uri=settings.boc_redirect_uri,
        sign_url=settings.boc_sign_url,
        origin_user_id=settings.boc_origin_user_id,
        ais_cache_seconds=settings.boc_ais_cache_s,
    )
    if settings.story_overlay:
        # Real sandbox calls, the demo scenario's business history (integrations/bank/overlay.py)
        return OverlayBankClient(live, MockBankClient(today=settings.today()))
    return live


def build_jinius_api(settings: Settings) -> JiniusApiClient:
    return JiniusApiClient(
        base_url=settings.jinius_api_base_url,
        client_id=settings.jinius_client_id,
        client_secret=settings.jinius_client_secret,
        timeout_s=settings.jinius_timeout_s,
        cache_s=settings.jinius_cache_s,
    )


def build_jinius_client(settings: Settings, source: str | None = None) -> JiniusClient:
    """demo -> mock. Otherwise real Jinius when its credentials are set (docs/jinius-setup.md):
    JINIUS_STORY=overlay keeps the demo story's invoices and bills on top of live calls, off shows
    the legal entity's own documents. Without credentials: the mock under the BoC overlay (the
    story needs its invoices), else no invoices or bills (rather than a client that fails)."""
    source = source or ("demo" if settings.mock_mode else "boc")
    mock = MockJiniusClient(today=settings.today())
    if source == "demo":
        return mock
    if not settings.jinius_configured:
        if source == "boc" and settings.story_overlay:
            return mock
        return EmptyJiniusClient()
    live = build_jinius_api(settings)
    if source == "boc" and settings.jinius_story == "overlay":
        return OverlayJiniusClient(live, mock, settings.jinius_mocked)
    return LiveJiniusClient(live, mock, settings.jinius_mocked)


def jinius_mode(settings: Settings) -> str:
    """For /integrations: demo | overlay (live calls, demo story) | live | missing."""
    if settings.mock_mode:
        return "demo"
    if not settings.jinius_configured:
        return "demo" if settings.story_overlay else "missing"
    return "overlay" if settings.jinius_story == "overlay" else "live"


def build_offers_provider(settings: Settings) -> OffersProvider:
    if settings.demo_story:
        return DemoCatalogueOffers()
    return JiniusMarketplaceOffers()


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

    # Invoices customers paid by card through JCC show as paid (a no-op until someone pays).
    return jcc_service.with_jcc_payments(db, _jinius_for(sources.source_for(db, "business")))


def build_jcc_gateway(settings: Settings, db: Session) -> JccGateway:
    """JCC_MODE=mock (default): the mock gateway and Pyxis's test page; test: JCC's test URL."""
    return jcc_service.build_gateway(settings, db)


def get_jcc_gateway(db: Annotated[Session, Depends(get_db)]) -> JccGateway:
    return build_jcc_gateway(get_settings(), db)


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
