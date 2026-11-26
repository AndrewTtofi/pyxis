from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.config import get_settings
from app.routers import audit, bank, forecast, proposals

settings = get_settings()

app = FastAPI(title="Tameio API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """Liveness plus a database check. Always 200 so the UI can show partial status."""
    return {
        "status": "ok",
        "database": "up" if db.db_is_up() else "down",
        "mock_mode": settings.mock_mode,
    }


app.include_router(bank.router)
app.include_router(audit.router)
app.include_router(forecast.router)
app.include_router(proposals.router)
