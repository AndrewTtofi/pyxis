"""Prometheus metrics for Pyxis (docs/monitoring.md).

Everything here is in-process (`prometheus_client`'s default registry, one uvicorn worker) and is
read at `GET /metrics` in the Prometheus text format. Labels are low-cardinality on purpose: route
templates (never raw paths), provider/operation names, agent names and fixed outcome words. No
ids, amounts, IBANs or user data ever go into a label.

`/metrics` is answered by `MetricsMiddleware` before any other middleware, so it is not in the
OpenAPI docs, gets no CORS headers and skips the CSRF/body/data-source middlewares. Locally it is
open; set METRICS_TOKEN to require `Authorization: Bearer <token>`, and in production Caddy does
not forward `/api/metrics` at all (deploy/Caddyfile).
"""

from __future__ import annotations

import asyncio
import contextvars
import functools
import hmac
import inspect
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from app.logs import event as log_event

# Structured log lines next to the counters (docs/logging.md): fixed words only, never amounts,
# ids or user data, the same rule as for labels.
_integration_log = logging.getLogger("pyxis.integrations")
_payment_log = logging.getLogger("pyxis.payments")
_proposal_log = logging.getLogger("pyxis.proposals")
_ai_log = logging.getLogger("pyxis.assistant")

# --- HTTP --------------------------------------------------------------------------------------
HTTP_REQUESTS = Counter(
    "pyxis_http_requests",
    "HTTP requests answered by the API.",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "pyxis_http_request_duration_seconds",
    "Time to answer an HTTP request.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)
HTTP_IN_FLIGHT = Gauge("pyxis_http_requests_in_flight", "HTTP requests being answered right now.")

# --- Integrations (BoC, Jinius, JCC) -------------------------------------------------------------
INTEGRATION_CALLS = Counter(
    "pyxis_integration_calls",
    "Calls to an integration client, by provider, operation, mode (mock/live) and outcome.",
    ["provider", "operation", "mode", "outcome"],
)
INTEGRATION_LATENCY = Histogram(
    "pyxis_integration_call_duration_seconds",
    "Time an integration call took.",
    ["provider", "operation", "mode"],
    buckets=(0.001, 0.005, 0.025, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)
INTEGRATION_TOKENS = Counter(
    "pyxis_integration_token_requests",
    "OAuth token requests to a provider (new tokens and refreshes), by outcome.",
    ["provider", "grant", "outcome"],
)

# --- Business ----------------------------------------------------------------------------------
PROPOSALS = Counter(
    "pyxis_proposals",
    "Agent proposals by agent and event (created, approved, dismissed, executed, failed).",
    ["agent", "event"],
)
PAYMENTS = Counter(
    "pyxis_payments",
    "Payments sent to the bank, by kind and outcome (ok, rejected, error, timeout).",
    ["kind", "outcome"],
)
FORECASTS = Counter("pyxis_forecast_computations", "Cash-flow forecast runs.")
FORECAST_LATENCY = Histogram(
    "pyxis_forecast_duration_seconds",
    "Time one cash-flow forecast run took.",
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5),
)
ASSISTANT_ANSWERS = Counter(
    "pyxis_assistant_answers",
    "Assistant answers by the engine that produced them (rules, llm).",
    ["engine"],
)
ASSISTANT_FALLBACKS = Counter(
    "pyxis_assistant_fallbacks",
    "Times the LLM engine failed and the rules engine answered instead.",
    ["reason"],
)

# --- AI: the assistant (rules or a model), the model calls behind it, and how people respond ---
AI_REQUESTS = Counter(
    "pyxis_ai_requests",
    "Assistant questions by engine that answered, workspace, language and outcome "
    "(answered, not_understood, fallback, error).",
    ["engine", "workspace", "lang", "outcome"],
)
AI_LATENCY = Histogram(
    "pyxis_ai_response_seconds",
    "Time from question to answer, by the engine that answered.",
    ["engine"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 3, 5, 8, 12),
)
AI_INTENTS = Counter(
    "pyxis_ai_intents",
    "What people ask: the rules intent, or the first tool the model used (chat = no tool).",
    ["engine", "intent"],
)
AI_TOOL_CALLS = Counter(
    "pyxis_ai_tool_calls",
    "Tools the model called while answering, by tool and outcome (ok, invalid_input).",
    ["tool", "outcome"],
)
LLM_CALLS = Counter(
    "pyxis_llm_calls",
    "Calls to the model API by provider, model and stop reason (end_turn, tool_use, max_tokens, "
    "refusal, error, ...).",
    ["provider", "model", "stop_reason"],
)
LLM_LATENCY = Histogram(
    "pyxis_llm_call_seconds",
    "Time one model API call took, by provider and model.",
    ["provider", "model"],
    buckets=(0.25, 0.5, 1, 1.5, 2, 3, 4, 6, 8, 12),
)
LLM_TOKENS = Counter(
    "pyxis_llm_tokens",
    "Model tokens by provider, model and kind (input, output, cache_read, cache_write).",
    ["provider", "model", "kind"],
)
SUGGESTION_RESPONSES = Counter(
    "pyxis_suggestion_responses",
    "How people answer Pyxis's personal suggestions and spending tips (approved, dismissed).",
    ["source", "response"],
)

AI_OUTCOMES = ("answered", "not_understood", "fallback", "error")


def ai_intent_label(intent: str) -> str:
    """Low-cardinality intent: rules intents as they are; 'llm:a,b' -> its first tool (older
    audit rows say 'claude:a,b')."""
    if intent.startswith(("llm:", "claude:")):
        return (intent.split(":", 1)[1].split(",")[0] or "chat")[:40]
    return (intent or "unknown")[:40]


def ai_answered(engine: str, workspace: str, lang: str, intent: str, seconds: float) -> None:
    label = ai_intent_label(intent)
    outcome = "not_understood" if label == "unknown" else "answered"
    AI_REQUESTS.labels(engine, workspace, lang, outcome).inc()
    AI_LATENCY.labels(engine).observe(seconds)
    AI_INTENTS.labels(engine, label).inc()
    log_event(_ai_log, logging.INFO, f"Assistant answered ({engine})", event="assistant_answer",
              engine=engine, intent=label, outcome=outcome, workspace=workspace, lang=lang,
              duration_ms=round(seconds * 1000, 1))  # fmt: skip


def llm_call(
    model: str,
    stop_reason: str,
    seconds: float,
    usage: object | None,
    provider: str = "anthropic",
) -> None:
    """One model API call. `usage` has Anthropic's attribute names (input_tokens, output_tokens,
    cache_read_input_tokens, cache_creation_input_tokens); the OpenAI-compatible path converts
    its `usage` to that shape (llm_providers.openai_usage)."""
    LLM_CALLS.labels(provider, model, stop_reason or "unknown").inc()
    LLM_LATENCY.labels(provider, model).observe(seconds)
    for kind, attr in (
        ("input", "input_tokens"),
        ("output", "output_tokens"),
        ("cache_read", "cache_read_input_tokens"),
        ("cache_write", "cache_creation_input_tokens"),
    ):
        n = getattr(usage, attr, None) if usage is not None else None
        if isinstance(n, int) and n > 0:
            LLM_TOKENS.labels(provider, model, kind).inc(n)


PAYMENT_KINDS = ("mass_payment", "payroll", "bill", "standing_order", "city_fee")
PAYMENT_OUTCOMES = ("ok", "rejected", "error", "timeout")
AGENTS = ("payments", "collections", "compliance", "financing", "funding", "procurement")
PROPOSAL_EVENTS = ("created", "approved", "dismissed", "executed", "failed")

# Start the known series at 0, so the first payment or proposal after a restart shows up in
# increase()/rate() (a series that is born at 1 has no earlier sample to compare with).
for _kind in PAYMENT_KINDS:
    for _outcome in PAYMENT_OUTCOMES:
        PAYMENTS.labels(kind=_kind, outcome=_outcome)
for _agent in AGENTS:
    for _event in PROPOSAL_EVENTS:
        PROPOSALS.labels(agent=_agent, event=_event)
for _engine in ("rules", "llm"):
    ASSISTANT_ANSWERS.labels(engine=_engine)
for _reason in ("error", "timeout"):
    ASSISTANT_FALLBACKS.labels(reason=_reason)
for _engine in ("rules", "llm"):
    for _ws in ("business", "personal"):
        for _lang in ("en", "el"):
            for _outcome in AI_OUTCOMES:
                AI_REQUESTS.labels(_engine, _ws, _lang, _outcome)
for _source in ("suggestion", "tip"):
    for _response in ("approved", "dismissed"):
        SUGGESTION_RESPONSES.labels(_source, _response)
for _provider in ("boc", "jinius"):
    for _outcome in ("ok", "error"):
        INTEGRATION_TOKENS.labels(_provider, "client_credentials", _outcome)


# --- Helpers -----------------------------------------------------------------------------------
def outcome_of(exc: BaseException) -> str:
    """timeout or error, for any exception an integration raised."""
    if isinstance(exc, httpx.TimeoutException | asyncio.TimeoutError | TimeoutError):
        return "timeout"
    code = getattr(exc, "code", "") or getattr(exc, "error_code", "")
    if isinstance(code, str) and "timeout" in code.lower():
        return "timeout"  # JiniusApiError keeps the httpx exception name (ReadTimeout, ...)
    return "error"


def proposal_event(agent: str, event: str) -> None:
    PROPOSALS.labels(agent=agent or "unknown", event=event).inc()
    level = logging.WARNING if event == "failed" else logging.INFO
    log_event(_proposal_log, level, f"Proposal {event} ({agent or 'unknown'})", event="proposal",
              agent=agent or "unknown", outcome=event)  # fmt: skip


def _log_payment(kind: str, outcome: str) -> None:
    level = logging.INFO if outcome == "ok" else logging.WARNING
    log_event(_payment_log, level, f"Payment {kind}: {outcome}", event="payment", kind=kind,
              outcome=outcome)  # fmt: skip


async def track_payment[T](kind: str, call: Awaitable[T]) -> T:
    """Await a payment call and count it: ok, rejected (the bank said no), error or timeout."""
    try:
        result = await call
    except Exception as e:
        PAYMENTS.labels(kind=kind, outcome=outcome_of(e)).inc()
        _log_payment(kind, outcome_of(e))
        raise
    status = getattr(result, "status", None)
    outcome = "rejected" if status == "rejected" else "ok"
    PAYMENTS.labels(kind=kind, outcome=outcome).inc()
    _log_payment(kind, outcome)
    return result


def timed_forecast[T](fn: Callable[..., T]) -> Callable[..., T]:
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> T:
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            FORECASTS.inc()
            FORECAST_LATENCY.observe(time.perf_counter() - start)

    return wrapper


# --- Integration client instrumentation ---------------------------------------------------------
# The provider whose instrumented call is running: a client calling its own public methods (the
# mock's bulk payment reading the balance) counts once, as the outer operation.
_active: contextvars.ContextVar[str | None] = contextvars.ContextVar("pyxis_metric", default=None)


def _wrap(fn: Callable[..., Awaitable[Any]], operation: str) -> Callable[..., Awaitable[Any]]:
    @functools.wraps(fn)
    async def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        mode = type(self).metrics_mode
        provider = type(self).metrics_provider
        if mode is None or _active.get() == provider:
            return await fn(self, *args, **kwargs)
        token = _active.set(provider)
        start = time.perf_counter()
        outcome = "ok"
        error_type = None
        try:
            return await fn(self, *args, **kwargs)
        except Exception as e:
            outcome = outcome_of(e)
            error_type = type(e).__name__
            raise
        finally:
            _active.reset(token)
            seconds = time.perf_counter() - start
            INTEGRATION_CALLS.labels(provider, operation, mode, outcome).inc()
            INTEGRATION_LATENCY.labels(provider, operation, mode).observe(seconds)
            log_event(
                _integration_log,
                logging.INFO if outcome == "ok" else logging.WARNING,
                f"{provider} {operation} ({mode}): {outcome}",
                event="integration_call", provider=provider, operation=operation, mode=mode,
                outcome=outcome, error_type=error_type, duration_ms=round(seconds * 1000, 1),
            )  # fmt: skip

    wrapper.__pyxis_metered__ = True  # type: ignore[attr-defined]
    return wrapper


class MeteredClient:
    """Mixin for the integration interfaces (BankClient, JiniusClient, JccGateway).

    Every public `async def` a subclass defines is timed and counted as
    `pyxis_integration_calls{provider, operation, mode, outcome}`. Concrete clients set
    `metrics_mode` to "mock" or "live"; wrappers that only route to other clients (overlay,
    composite, imported, empty) leave it None so a call is not counted twice. Subclassing keeps
    `isinstance` checks working, unlike a proxy object.
    """

    metrics_provider: str = "unknown"
    metrics_mode: str | None = None

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for name, attr in list(vars(cls).items()):
            if name.startswith("_") or not inspect.iscoroutinefunction(attr):
                continue
            if getattr(attr, "__isabstractmethod__", False) or getattr(
                attr, "__pyxis_metered__", False
            ):
                continue
            setattr(cls, name, _wrap(attr, name))


def count_token(provider: str, grant: str, ok: bool) -> None:
    outcome = "ok" if ok else "error"
    INTEGRATION_TOKENS.labels(provider, grant, outcome).inc()
    log_event(_integration_log, logging.INFO if ok else logging.WARNING,
              f"{provider} token ({grant}): {outcome}", event="token_request", provider=provider,
              grant=grant, outcome=outcome)  # fmt: skip


# --- ASGI middleware ---------------------------------------------------------------------------
class MetricsMiddleware:
    """Outermost middleware: serves GET /metrics and records every other request.

    The route label is the matched route's template (`/proposals/{proposal_id}/approve`), or
    "unmatched" for 404s, so random paths can't grow the series count.
    """

    def __init__(self, app: Any, token: str = "") -> None:
        self.app = app
        self.token = token

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope["path"] == "/metrics":
            await self._serve(scope, send)
            return

        status = {"code": 500}

        async def send_wrapper(message: dict) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        method = scope["method"] if scope["method"] in _METHODS else "OTHER"
        HTTP_IN_FLIGHT.inc()
        start = time.perf_counter()
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            HTTP_IN_FLIGHT.dec()
            route = scope.get("route")
            template = getattr(route, "path", None) or "unmatched"
            HTTP_REQUESTS.labels(method, template, str(status["code"])).inc()
            HTTP_LATENCY.labels(method, template).observe(time.perf_counter() - start)

    async def _serve(self, scope: dict, send: Any) -> None:
        headers = dict(scope.get("headers") or [])
        if self.token:
            given = headers.get(b"authorization", b"").decode("latin-1")
            if not hmac.compare_digest(given, f"Bearer {self.token}"):
                await _plain(send, 401, b"Unauthorized\n", b"text/plain; charset=utf-8")
                return
        if scope["method"] not in ("GET", "HEAD"):
            await _plain(send, 405, b"Method Not Allowed\n", b"text/plain; charset=utf-8")
            return
        body = generate_latest()
        await _plain(send, 200, body if scope["method"] == "GET" else b"", CONTENT_TYPE_LATEST)


_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


async def _plain(send: Any, status: int, body: bytes, content_type: bytes | str) -> None:
    ctype = content_type.encode() if isinstance(content_type, str) else content_type
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", ctype), (b"cache-control", b"no-store")],
        }
    )
    await send({"type": "http.response.body", "body": body})
