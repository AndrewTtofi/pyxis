from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import db, logs, metrics, sources
from app.config import get_settings
from app.funds import LocalizedError
from app.integrations.factory import jinius_mode
from app.integrations.jinius.base import JiniusUnavailable
from app.partner import PARTNER_TAG_META
from app.routers import (
    actions,
    afford,
    alerts,
    assistant,
    audit,
    bank,
    banking,
    big_goals,
    brief,
    cashflow,
    city,
    financing,
    forecast,
    funding,
    goal_path,
    growth,
    importer,
    inbox,
    inventory,
    jcc,
    jinius,
    ledger,
    loans,
    offers,
    opportunities,
    partner_boc,
    partner_jinius,
    personal,
    plans,
    profile,
    proposals,
    reports,
    staff,
    transactions,
    value,
)

settings = get_settings()
logs.setup_logging(settings.log_format, settings.log_level)

app = FastAPI(title="Pyxis API", version="0.1.0", openapi_tags=[PARTNER_TAG_META])
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
    # Content-Disposition: file downloads (e.g. the reports PDF) keep their name.
    # X-Request-ID: the id to search for in the logs (docs/logging.md).
    expose_headers=["Content-Disposition", "X-Request-ID"],
)


UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def reject_cross_site_writes(request: Request, call_next):
    """CSRF guard: writes must come from an allowed origin (or from no browser origin)."""
    if request.method in UNSAFE_METHODS:
        origin = request.headers.get("origin")
        site = request.headers.get("sec-fetch-site")
        if (origin and origin not in settings.cors_origin_list) or site == "cross-site":
            return JSONResponse({"detail": "Cross-site request blocked"}, status_code=403)
    return await call_next(request)


# The largest request body: a 5 MB statement upload plus the multipart envelope. Starlette spools
# an upload to disk before the route sees it, so the size is checked here first (S7.2). Bodies
# without a Content-Length (chunked) are capped by Caddy's request_body limit in production.
MAX_BODY_BYTES = 6 * 1024 * 1024


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length is not None:
        if not length.isdigit():
            return JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
        if int(length) > MAX_BODY_BYTES:
            return JSONResponse(
                {"detail": {"en": "The file is larger than 5 MB.",
                            "el": "Το αρχείο είναι μεγαλύτερο από 5 MB."}},
                status_code=413,
            )  # fmt: skip
    return await call_next(request)


# Security headers on every API response, so they hold wherever the API runs (Caddy sets the same
# family on the single-VM deploy; Azure Container Apps and local runs have no proxy in front).
# No script CSP here: /docs (Swagger UI) loads its JS from a CDN. JSON is never framed or sniffed,
# and account data is not kept in shared caches.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "frame-ancestors 'none'",
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, header in SECURITY_HEADERS.items():
        response.headers.setdefault(name, header)
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.middleware("http")
async def data_sources_snapshot(request: Request, call_next):
    """Read each workspace's data source once per request (docs/own-data.md)."""
    token = sources.load_for_request()
    try:
        return await call_next(request)
    finally:
        sources.reset_request(token)


@app.exception_handler(JiniusUnavailable)
async def jinius_unavailable(request: Request, exc: JiniusUnavailable) -> JSONResponse:
    """Jinius can't be reached or lacks the feature: 503, like the routers' own handling."""
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.exception_handler(LocalizedError)
async def localized_error(request: Request, exc: LocalizedError) -> JSONResponse:
    """An error the owner reads, in both languages (e.g. B3 "the account can't cover it")."""
    return JSONResponse(
        {"detail": exc.en, "detail_el": exc.el, "code": exc.code}, status_code=exc.status_code
    )


@app.get("/health")
def health() -> dict:
    """Liveness plus a database check. Always 200 so the UI can show partial status."""
    return {
        "status": "ok",
        "database": "up" if db.db_is_up() else "down",
        "mock_mode": settings.mock_mode,
    }


@app.get("/integrations")
def integrations() -> dict:
    """Which integrations are live and which fall back to demo data (for the onboarding UI)."""
    return {
        "mock_mode": settings.mock_mode,
        "bank": "demo" if settings.mock_mode else "boc_sandbox",
        # demo | overlay (live sandbox calls, demo story numbers) | sandbox
        "story": settings.story,
        # demo | overlay (live Jinius calls, demo story numbers) | live | missing
        "jinius": jinius_mode(settings),
        "smart_city_signal": settings.smart_city_signal,
    }


app.include_router(bank.router)
app.include_router(audit.router)
app.include_router(forecast.router)
app.include_router(proposals.router)
app.include_router(cashflow.router)
app.include_router(ledger.router)
app.include_router(profile.router)
app.include_router(brief.router)
app.include_router(inbox.router)
app.include_router(reports.router)
app.include_router(financing.router)
app.include_router(growth.router)
app.include_router(alerts.router)
app.include_router(afford.router)
app.include_router(personal.router)
app.include_router(offers.router)
app.include_router(assistant.router)
app.include_router(importer.router)
app.include_router(banking.router)
app.include_router(city.router)
app.include_router(jcc.router)
app.include_router(jinius.router)
app.include_router(actions.router)
app.include_router(inventory.router)
app.include_router(opportunities.router)
app.include_router(opportunities.market)
app.include_router(partner_jinius.router)
app.include_router(loans.router)
app.include_router(partner_boc.router)
app.include_router(funding.router)
app.include_router(plans.router)
app.include_router(staff.router)
app.include_router(transactions.router)
app.include_router(goal_path.router)  # before big_goals: /{id}/path
app.include_router(big_goals.router)
app.include_router(value.router)

# Added last = outermost: serves GET /metrics (no CORS, not in /docs) and times every request.
app.add_middleware(metrics.MetricsMiddleware, token=settings.metrics_token)
# Outside that: a request id for every request (X-Request-ID) and one access log line.
app.add_middleware(logs.RequestLogMiddleware)
