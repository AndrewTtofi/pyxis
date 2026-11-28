"""Structured logs and request ids (docs/logging.md).

LOG_FORMAT=json (the default in docker-compose.yml) writes one JSON object per line to stdout:
timestamp, level, logger, message, request_id, and for some lines method/route/status/duration_ms
(one access line per request, replacing uvicorn's plain access log) or provider/operation/mode/
outcome (integration calls). Filebeat decodes them into Elasticsearch, so every field is searchable
in Kibana. With LOG_FORMAT=text (the default outside compose) nothing is configured, so pytest and
`uvicorn --reload` output stays as it was.

What never goes into a log line: tokens, secrets, IBANs, account numbers, names, amounts,
request or response bodies, or question text. Only the fields in `FIELDS` are written from
`extra=`, and `redact()` masks IBAN-, account-number- and token-shaped text in every message and
stack trace as a second line of defence.
"""

from __future__ import annotations

import contextvars
import json
import logging
import re
import sys
import time
import traceback
import uuid
from datetime import UTC, datetime
from typing import Any

REQUEST_ID_HEADER = "x-request-id"
_request_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "pyxis_request_id", default=None
)
_VALID_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

# The only `extra=` keys a JSON line may carry: fixed words, route templates, numbers.
FIELDS = (
    "request_id", "event", "method", "route", "status", "duration_ms",
    "provider", "operation", "mode", "outcome", "grant", "kind", "agent",
    "engine", "intent", "workspace", "lang", "reason", "error_type", "model",
)  # fmt: skip

_REDACTIONS = (
    # Authorization headers and OAuth fields
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer [redacted]"),
    (
        re.compile(
            r"(?i)\b(access_token|refresh_token|id_token|client_secret|password|api[_-]?key|"
            r"secret|token)(\"?\s*[:=]\s*\"?)[^\s\"&,}]+"
        ),
        r"\1\2[redacted]",
    ),
    # IBANs (CY17 0020 0128 0000 0012 0052 7600, with or without spaces)
    (re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b"), "[iban]"),
    # Account and card numbers: 9+ digits in a row
    (re.compile(r"\b\d{9,}\b"), "[number]"),
)


def redact(text: str) -> str:
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def current_request_id() -> str | None:
    return _request_id.get()


# Stamp the request id on every record when it is made (not when it is formatted), so a record
# handled later or elsewhere still carries the request it came from.
_base_factory = logging.getLogRecordFactory()
if not getattr(_base_factory, "__pyxis__", False):

    def _record_factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        rec = _base_factory(*args, **kwargs)
        rid = _request_id.get()
        if rid is not None:
            rec.pyxis_request_id = rid  # not "request_id", so extra={"request_id": ...} works
        return rec

    _record_factory.__pyxis__ = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(_record_factory)


class JsonFormatter(logging.Formatter):
    """One JSON object per record, with the allowed fields only."""

    def format(self, record: logging.LogRecord) -> str:
        out: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        request_id = getattr(record, "request_id", None) or getattr(record, "pyxis_request_id", "")
        if request_id:
            out["request_id"] = request_id
        for key in FIELDS:
            if key == "request_id":
                continue
            value = getattr(record, key, None)
            if value is not None:
                out[key] = value
        if record.exc_info and record.exc_info[0] is not None:
            out.setdefault("error_type", record.exc_info[0].__name__)
            out["stack"] = redact("".join(traceback.format_exception(*record.exc_info)))
        return json.dumps(out, ensure_ascii=False, default=str)


def setup_logging(fmt: str, level: str = "INFO") -> None:
    """LOG_FORMAT=json: JSON lines on stdout for the app and uvicorn, no plain access log."""
    if fmt.strip().lower() != "json":
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.strip().upper() or "INFO")
    # uvicorn's startup and error lines go through the JSON handler too.
    for name in ("uvicorn", "uvicorn.error"):
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.propagate = True
    # RequestLogMiddleware writes the access line (with the route template and request id).
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False
    access.disabled = True


access_log = logging.getLogger("pyxis.access")
# Polled every few seconds by probes and scrapers: debug, so they don't drown the real traffic.
_QUIET_ROUTES = {"/health"}


class RequestLogMiddleware:
    """Outermost middleware: a request id per request and one access line.

    Accepts a well-formed incoming X-Request-ID (from a proxy or the iOS app), or makes one, and
    returns it on the response. The access line has the route template (as in the metrics), never
    the raw path, query string, headers or body.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = ""
        for key, value in scope.get("headers") or []:
            if key == b"x-request-id":
                incoming = value.decode("latin-1")
                break
        request_id = incoming if _VALID_ID.match(incoming) else uuid.uuid4().hex
        token = _request_id.set(request_id)
        status = {"code": 500}

        async def send_wrapper(message: dict) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                headers = [
                    (k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        start = time.perf_counter()
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            if scope["path"] != "/metrics":
                self._log(scope, status["code"], time.perf_counter() - start, request_id)
            _request_id.reset(token)

    @staticmethod
    def _log(scope: dict, code: int, seconds: float, request_id: str) -> None:
        route = getattr(scope.get("route"), "path", None) or "unmatched"
        method = scope["method"]
        if code >= 500:
            level = logging.ERROR
        elif route in _QUIET_ROUTES:
            level = logging.DEBUG
        else:
            level = logging.INFO
        if not access_log.isEnabledFor(level):
            return
        ms = round(seconds * 1000, 1)
        access_log.log(
            level,
            "%s %s %s %.1fms",
            method,
            route,
            code,
            ms,
            extra={
                "event": "http_request",
                "request_id": request_id,
                "method": method,
                "route": route,
                "status": code,
                "duration_ms": float(ms),
            },
        )


def event(logger: logging.Logger, level: int, message: str, **fields: Any) -> None:
    """Log a structured event; only the keys in FIELDS reach the JSON line."""
    if logger.isEnabledFor(level):
        logger.log(level, message, extra=fields)
