"""Single place that decides mock vs real clients. MOCK_MODE=true -> every integration is a mock.

Use as FastAPI dependencies, e.g. `bank: BankClient = Depends(get_bank_client)`.
"""

from functools import lru_cache

from app.config import Settings, get_settings
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BocSandboxClient
from app.integrations.bank.mock import MockBankClient
from app.integrations.jinius.api_client import JiniusApiClient
from app.integrations.jinius.base import JiniusClient
from app.integrations.jinius.mock import MockJiniusClient


def build_bank_client(settings: Settings) -> BankClient:
    if settings.mock_mode:
        return MockBankClient(today=settings.today())
    return BocSandboxClient(
        base_url=settings.boc_api_base_url,
        client_id=settings.boc_client_id,
        client_secret=settings.boc_client_secret,
        redirect_uri=settings.boc_redirect_uri,
        sign_url=settings.boc_sign_url,
        origin_user_id=settings.boc_origin_user_id,
    )


def build_jinius_client(settings: Settings) -> JiniusClient:
    if settings.mock_mode:
        return MockJiniusClient(today=settings.today())
    return JiniusApiClient(base_url=settings.jinius_api_base_url, api_key=settings.jinius_api_key)


# Cached so mocks keep their in-memory state (consents, payments) across requests.
@lru_cache
def get_bank_client() -> BankClient:
    return build_bank_client(get_settings())


@lru_cache
def get_jinius_client() -> JiniusClient:
    return build_jinius_client(get_settings())
