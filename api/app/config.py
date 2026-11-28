from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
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
    # Where the web callback may hand the consent back to a native app (comma-separated allow-list;
    # `POST /bank/connect {"return_to": ...}` must match one exactly). See docs/ios.md.
    boc_app_return_urls: str = "pyxis://bank/callback"
    # Sent as the originUserId header (value from BoC's sandbox Postman environment)
    boc_origin_user_id: str = "999999"
    # With MOCK_MODE=false, what the business data is (README.md, "Switch to the live ... sandbox"):
    #   overlay: every bank call is a real sandbox call (consent, account ids and names, the
    #            balance call, mass payments), but the 6-month history, balance figure,
    #            invoices and bills come from the demo scenario, so the demo story holds.
    #   off:     the sandbox's own data only (EUR 50,000, a few 2020 test credits).
    boc_story: Literal["overlay", "off"] = "overlay"
    # Seconds to reuse an account-information response (accounts, balance, statement)
    boc_ais_cache_s: float = 300.0

    # Jinius Integrations API (docs/jinius-api-reference.md, docs/jinius-setup.md). OAuth 2.0 client
    # credentials from Jinius -> Settings -> Developer; the token carries the legal entity.
    # Integration environment: https://api.integration.platform.cy
    jinius_api_base_url: str = ""
    jinius_client_id: str = ""
    jinius_client_secret: str = ""
    jinius_api_key: str = ""  # deprecated (pre-docs guess); ignored by the real client
    jinius_timeout_s: float = 20.0
    # Seconds to reuse a list response (receivable/payable invoices, shops, orders)
    jinius_cache_s: float = 120.0
    # With real Jinius credentials and MOCK_MODE=false, what the Jinius numbers are:
    #   overlay: real calls (token, invoice lists, shops, remittance file validation), but the
    #            invoices, bills and sales shown are the demo scenario's, so the demo story holds.
    #   off:     the Jinius legal entity's own documents only.
    jinius_story: Literal["overlay", "off"] = "overlay"
    # Features the Jinius API has no endpoint for; with real Jinius they keep using the mock
    # gateway (comma-separated: invites, tenders, shop). Leave one out and it answers 503.
    jinius_mock_features: str = "invites,tenders,shop"
    # What happens on Jinius when the owner approves the BoC supplier batch:
    #   advice: validate the batch as a Jinius remittance advice file (no money moves) and mark
    #           the supplier invoices that came from Jinius as paid there, with the batch reference.
    #   pay:    Jinius pays instead of the BoC mass payment (POST /v3/remittances: Jinius initiates
    #           the payments in 1bank and emails each supplier its remittance advice).
    #   off:    nothing on Jinius.
    jinius_remittance_mode: Literal["advice", "pay", "off"] = "advice"
    # BoC account number (digits only) that pays remittances; empty = the batch's debtor account
    jinius_debtor_account: str = ""

    # JCC card payments (pay links in reminders, counter QR). mock = Pyxis's own test page and a
    # simulated gateway (default, no account needed); test = JCC's test gateway with the API
    # user from the free sandbox sign-up.
    jcc_mode: Literal["mock", "test"] = "mock"
    jcc_test_base_url: str = "https://gateway-test.jcc.com.cy/payment/rest"
    jcc_username: str = ""
    jcc_password: str = ""
    # Public URLs the customer's browser and JCC's callback reach (pay page, callback endpoint)
    public_web_url: str = "http://localhost:3000"
    public_api_url: str = "http://localhost:8000"

    # Partner API (/partner/v1, app/partner, docs/partner-api.md): one key per partner, sent as
    # X-Partner-Key. Empty = the dev default while MOCK_MODE is on, disabled otherwise.
    partner_boc_key: str = ""
    partner_jinius_key: str = ""
    # Optional webhooks, POSTed when an item arrives (HMAC-SHA256 over the body with the key)
    partner_boc_webhook_url: str = ""
    partner_jinius_webhook_url: str = ""
    # Demo data only: the mock partner decides automatically this many seconds after submission
    # (unless an officer has opened the item in the portal). <= 0 decides at once; -1 = never.
    partner_auto_decision_s: float = 4.0

    # Assistant ("Ask", docs/assistant-api.md): "rules" (default, offline, free) or "llm" (a
    # language model with tool use; "claude" is the older name for llm + anthropic). Falls back
    # to rules on any error or after llm_timeout_s seconds.
    assistant_engine: str = "rules"
    # Which model (app/assistant/llm_providers.py): anthropic (default), openai, gemini, mistral,
    # groq, openrouter, azure_openai, ollama, lmstudio, vllm, llamacpp, custom.
    llm_provider: str = ""
    llm_model: str = ""  # empty = the provider's default
    llm_api_key: str = ""  # empty = the provider's own key below; local providers need none
    llm_base_url: str = ""  # empty = the provider's default URL
    # Local models are slower: 30+ s is usual. ASSISTANT_TIMEOUT_S is the older name.
    llm_timeout_s: float = Field(
        8.0, validation_alias=AliasChoices("llm_timeout_s", "assistant_timeout_s")
    )
    assistant_model: str = ""  # older name for LLM_MODEL (Claude only)
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    mistral_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    azure_openai_api_key: str = ""
    # IBM watsonx (reserved; not used by the assistant)
    watsonx_api_key: str = ""
    watsonx_project_id: str = ""
    watsonx_url: str = ""

    # GET /metrics (Prometheus, docs/monitoring.md). Empty = open (local); set it to require
    # `Authorization: Bearer <token>`. Production Caddy does not forward /api/metrics at all.
    metrics_token: str = ""

    # Logs (docs/logging.md): "json" = one JSON object per line with request_id, route, status, ...
    # (the default in docker-compose.yml, read by Filebeat); "text" = uvicorn's plain output.
    log_format: str = "text"  # anything but "json" (including empty) means text
    log_level: str = "INFO"

    @property
    def story_overlay(self) -> bool:
        """Live BoC sandbox calls with the demo scenario's business history layered on top."""
        return not self.mock_mode and self.boc_story == "overlay"

    @property
    def demo_story(self) -> bool:
        """The business numbers are the demo scenario's (offline mocks or the overlay)."""
        return self.mock_mode or self.story_overlay

    @property
    def story(self) -> str:
        """For the UI's mode badge: demo (offline), overlay (sandbox + demo story), sandbox."""
        if self.mock_mode:
            return "demo"
        return "overlay" if self.story_overlay else "sandbox"

    def today(self, workspace: str = "business") -> date:
        """The pinned demo date while that workspace shows demo data; otherwise the real date."""
        if self.demo_story and self.demo_today:
            from app.sources import is_demo_now

            if is_demo_now(workspace):
                return self.demo_today
        return date.today()

    @property
    def jinius_configured(self) -> bool:
        return bool(
            self.jinius_api_base_url and self.jinius_client_id and self.jinius_client_secret
        )

    @property
    def jinius_mocked(self) -> set[str]:
        return {f.strip() for f in self.jinius_mock_features.split(",") if f.strip()}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
