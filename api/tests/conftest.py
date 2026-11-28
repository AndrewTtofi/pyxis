"""Test setup: a separate `<db>_test` Postgres database, mock integrations, clean tables per test.

This must run before any `app` import, because the engine is created at import time.
"""

import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

os.environ["MOCK_MODE"] = "true"
# Never reach the real Jinius integration environment from tests, even when .env has credentials.
for _k in ("JINIUS_API_BASE_URL", "JINIUS_CLIENT_ID", "JINIUS_CLIENT_SECRET"):
    os.environ[_k] = ""
# Never call a real language model either: the rules engine, unless a test opts in (mocked).
os.environ["ASSISTANT_ENGINE"] = "rules"
os.environ["LLM_TIMEOUT_S"] = "8"
for _k in ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL", "ASSISTANT_MODEL",
           "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY",
           "GROQ_API_KEY", "OPENROUTER_API_KEY", "AZURE_OPENAI_API_KEY"):  # fmt: skip
    os.environ[_k] = ""
_base_url = make_url(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://app:app@localhost:5432/app")
)
_test_url = _base_url.set(database=f"{_base_url.database}_test")
os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)

_admin = create_engine(
    _base_url.set(database="postgres").render_as_string(hide_password=False),
    isolation_level="AUTOCOMMIT",
)
with _admin.connect() as conn:
    exists = conn.execute(
        text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": _test_url.database}
    ).scalar()
    if not exists:
        conn.execute(text(f'CREATE DATABASE "{_test_url.database}"'))
_admin.dispose()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401
from app.db import Base, engine  # noqa: E402
from app.integrations import factory  # noqa: E402

Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)


@pytest.fixture(autouse=True)
def _clean_state():
    with engine.begin() as conn:
        conn.execute(text("SET LOCAL pyxis.allow_audit_delete = 'on'"))
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    factory.get_bank_client.cache_clear()
    factory.get_jinius_client.cache_clear()
    yield


@pytest.fixture
def client() -> TestClient:
    from app.main import app

    return TestClient(app)
