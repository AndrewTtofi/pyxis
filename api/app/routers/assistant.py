"""Assistant ("Ask"): a conversational CFO over the live data, in English and Greek.

Contract: docs/assistant-api.md. The assistant reads and prepares; it never acts. Each turn
writes one audit entry (actor "assistant"); the actions it offers are buttons that call the
existing endpoints, which audit themselves.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app import audit, metrics
from app.assistant import llm_engine, llm_providers, rules_engine
from app.assistant.llm_providers import LLMConfig
from app.assistant.rules_engine import Answer
from app.assistant.tools import Ctx
from app.config import get_settings
from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.routers.bank import _bank_error
from app.routers.profile import account_type

log = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant", tags=["assistant"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]

MAX_MESSAGES = 20
PAGE_PATH = re.compile(r"/[A-Za-z0-9/_.-]{0,199}")
MAX_CHARS = 2000
AUDIT_TEXT = 200


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_CHARS)


class ChatIn(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=MAX_MESSAGES)
    workspace: Literal["business", "personal"] = "business"
    lang: Literal["en", "el"] = "en"
    page: str | None = Field(default=None, max_length=200)

    @field_validator("page")
    @classmethod
    def _page_is_a_path(cls, v: str | None) -> str | None:
        """`page` goes into the model's system prompt, so only an app path is kept (S7.5): free text
        there would be an instruction channel. Anything else is dropped, not refused."""
        return v if v is not None and PAGE_PATH.fullmatch(v) else None

    @field_validator("messages")
    @classmethod
    def _last_is_user(cls, v: list[Message]) -> list[Message]:
        if v[-1].role != "user":
            raise ValueError("The last message must be from the user")
        if not v[-1].content.strip():
            raise ValueError("Ask a question")
        return v


class ChatOut(BaseModel):
    reply: str
    engine: Literal["rules", "llm"]
    # Only with engine "llm": provider id (anthropic, openai, ollama, ...), its display name for
    # the "Answers by AI (...)" line, and the model id.
    provider: str | None = None
    provider_label: str | None = None
    model: str | None = None
    cards: list[dict]
    actions: list[dict]
    suggestions: list[str]


class SuggestionsOut(BaseModel):
    suggestions: list[str]


def allowed_workspace(db: Session, workspace: str) -> tuple[str, str]:
    """(workspace, account type): a personal-only user is always on the personal side, a
    business-only user on the business side."""
    kind = account_type(db)
    if kind in ("business", "personal"):
        return kind, kind
    return workspace, kind


def llm_config() -> LLMConfig | None:
    """The model for Ask Pyxis, or None for the rules engine (the default)."""
    return llm_providers.resolve(get_settings())


async def _answer(ctx: Ctx, body: ChatIn) -> tuple[Answer, LLMConfig | None]:
    """The answer and the model that gave it (None = the rules engine)."""
    messages = [m.model_dump() for m in body.messages]
    started = time.perf_counter()
    cfg = llm_config()
    if cfg is not None:
        try:
            a = await asyncio.wait_for(
                llm_engine.answer(ctx, messages, body.page, cfg), timeout=cfg.timeout_s
            )
            metrics.ASSISTANT_ANSWERS.labels(engine="llm").inc()
            metrics.ai_answered(
                "llm", ctx.workspace, ctx.lang, a.intent, time.perf_counter() - started
            )
            return a, cfg
        except Exception as e:  # noqa: BLE001 - any failure (incl. timeout) falls back to rules
            timeout = isinstance(e, (TimeoutError, httpx.TimeoutException))
            log.warning(
                "LLM engine (%s) failed, using rules: %s",
                cfg.provider,
                type(e).__name__,
                extra={"event": "assistant_fallback", "engine": "llm", "provider": cfg.provider,
                       "model": cfg.model, "reason": "timeout" if timeout else "error",
                       "error_type": type(e).__name__},
            )  # fmt: skip
            metrics.ASSISTANT_FALLBACKS.labels(reason="timeout" if timeout else "error").inc()
            metrics.AI_REQUESTS.labels("llm", ctx.workspace, ctx.lang, "fallback").inc()
            ctx.db.rollback()  # a cancelled tool may have left the read transaction mid-way
    try:
        a = await rules_engine.answer(ctx, messages)
    except Exception:
        metrics.AI_REQUESTS.labels("rules", ctx.workspace, ctx.lang, "error").inc()
        raise
    metrics.ASSISTANT_ANSWERS.labels(engine="rules").inc()
    metrics.ai_answered("rules", ctx.workspace, ctx.lang, a.intent, time.perf_counter() - started)
    return a, None


def _number_actions(actions: list[dict]) -> list[dict]:
    """Stable ids a1, a2, … and no duplicate buttons (same path/href and body)."""
    seen, out = set(), []
    for a in actions:
        key = (a.get("href"), a.get("method"), a.get("path"), repr(a.get("body")))
        if key in seen:
            continue
        seen.add(key)
        out.append({"id": f"a{len(out) + 1}", **a})
    return out


@router.post("/chat", response_model=ChatOut)
async def chat(body: ChatIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> ChatOut:
    settings = get_settings()
    workspace, kind = allowed_workspace(db, body.workspace)
    body.workspace = workspace  # type: ignore[assignment]
    today = settings.today(workspace)
    ctx = Ctx(db, bank, jinius, body.lang, workspace, today, kind)  # 409 if no bank
    try:
        a, cfg = await _answer(ctx, body)
    except BankApiError as e:
        raise _bank_error(e) from e
    question = body.messages[-1].content.strip()
    audit.record(
        db,
        actor="assistant",
        action="assistant.answer",
        entity_type="assistant_turn",
        summary=a.intent,
        summary_el=a.intent,
        details={
            "engine": "llm" if cfg else "rules",
            "provider": cfg.provider if cfg else None,
            "model": cfg.model if cfg else None,
            "workspace": body.workspace,
            "lang": body.lang,
            "page": body.page,
            "question": question[:AUDIT_TEXT],
            "actions": len(a.actions),
        },
    )
    db.commit()
    return ChatOut(
        reply=a.reply,
        engine="llm" if cfg else "rules",
        provider=cfg.provider if cfg else None,
        provider_label=cfg.label if cfg else None,
        model=cfg.model if cfg else None,
        cards=a.cards,
        actions=_number_actions(a.actions),
        suggestions=a.suggestions[:4],
    )


@router.get("/suggestions", response_model=SuggestionsOut)
async def suggestions(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    workspace: Annotated[Literal["business", "personal"], Query()] = "business",
    lang: Annotated[Literal["en", "el"], Query()] = "en",
) -> SuggestionsOut:
    workspace, kind = allowed_workspace(db, workspace)
    today = get_settings().today(workspace)
    ctx = Ctx(db, bank, jinius, lang, workspace, today, kind)  # 409 if no bank
    try:
        return SuggestionsOut(suggestions=await rules_engine.starters(ctx))
    except BankApiError as e:
        raise _bank_error(e) from e
