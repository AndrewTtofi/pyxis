from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The single .env lives at the repo root; api/.env is also accepted.
_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_ROOT / ".env", _ROOT / "api" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mock_mode: bool = True
    # In MOCK_MODE the demo scenario is pinned to this as-of date so every rehearsal tells the
    # same story. Real (sandbox) mode always uses the real date.
    demo_today: date | None = date(2026, 11, 27)
    # Smart Nicosia footfall signal adjusts the revenue forecast (retail & hospitality in Nicosia)
    smart_city_signal: bool = True
    business_sector: str = "bakery"
    business_city: str = "Nicosia"
    database_url: str = "postgresql+psycopg://app:app@localhost:5432/app"
    cors_origins: str = "http://localhost:3000"

    # Bank of Cyprus sandbox
    boc_api_base_url: str = "https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/psd2"
    # Sandbox-only JWS signing simulation for payments (no production equivalent)
    boc_sign_url: str = (
        "https://sandbox-apis.bankofcyprus.com/df-boc-org-sb/sb/jwssignverifyapi/sign"
    )
    boc_client_id: str = ""
    boc_client_secret: str = ""
    boc_redirect_uri: str = "http://localhost:3000/callback/boc"
    # Sent as the originUserId header (value from BoC's sandbox Postman environment)
    boc_origin_user_id: str = "999999"

    # Jinius
    jinius_api_base_url: str = ""
    jinius_api_key: str = ""

    # LLM
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    watsonx_api_key: str = ""
    watsonx_project_id: str = ""
    watsonx_url: str = ""

    # Assistant ("Ask"): "rules" (default, offline) or "claude" (needs ANTHROPIC_API_KEY; falls
    # back to rules on any error or after assistant_timeout_s seconds).
    assistant_engine: str = "rules"
    anthropic_api_key: str = ""
    assistant_model: str = "claude-opus-5-5"
    assistant_timeout_s: float = 8.0

    def today(self, workspace: str = "business") -> date:
        """The pinned demo date while that workspace shows demo data; otherwise the real date."""
        if self.mock_mode and self.demo_today:
            from app.sources import is_demo_now

            if is_demo_now(workspace):
                return self.demo_today
        return date.today()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
