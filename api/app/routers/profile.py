"""Business profile and preferences, bank-consent details and "download my data" (Settings page)."""

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db
from app.demo.scenario import build_scenario
from app.integrations.bank.base import ConsentStatus
from app.models import AuditLog, BusinessProfile, Proposal
from app.routers.bank import latest_connection

router = APIRouter(tags=["profile"])

DbDep = Annotated[Session, Depends(get_db)]

# Consent terms requested from the bank (see docs/security.md, "Consent").
CONSENT_VALID_DAYS = 180
CONSENT_MAX_PAYMENTS = 100
CONSENT_MAX_AMOUNT_CENTS = 5_000_000
MAX_BUFFER_CENTS = 100_000_000  # €1,000,000: a sanity cap, not a business rule

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_VAT = re.compile(r"^CY\d{8}[A-Z]$")

# Field labels for the audit summary, in both languages.
_LABELS: dict[str, tuple[str, str]] = {
    "name": ("business name", "επωνυμία"),
    "owner_name": ("owner name", "όνομα ιδιοκτήτη"),
    "sector": ("sector", "κλάδος"),
    "city": ("city", "πόλη"),
    "vat_number": ("VAT number", "αριθμός ΦΠΑ"),
    "email": ("email", "email"),
    "language": ("language", "γλώσσα"),
    "cash_buffer_cents": ("cash safety buffer", "αποθεματικό ασφαλείας"),
    "brief_enabled": ("weekly brief", "εβδομαδιαία ενημέρωση"),
    "brief_weekday": ("brief day", "ημέρα ενημέρωσης"),
    "alert_shortfall": ("shortfall alerts", "ειδοποιήσεις ελλείμματος"),
    "alert_overdue": ("overdue invoice alerts", "ειδοποιήσεις ληξιπρόθεσμων τιμολογίων"),
    "account_type": ("account type", "τύπος λογαριασμού"),
}
# Personal data: the audit log records that these changed, never their values.
_PERSONAL = {"name", "owner_name", "vat_number", "email"}


AccountType = Literal["business", "personal", "both"]


class ProfileIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    owner_name: str = Field(default="", max_length=120)
    sector: str = Field(min_length=1, max_length=64)
    city: str = Field(min_length=1, max_length=64)
    vat_number: str = Field(default="", max_length=32)
    email: str = Field(default="", max_length=200)
    language: Literal["en", "el"] = "en"
    cash_buffer_cents: int = Field(default=0, ge=0, le=MAX_BUFFER_CENTS)
    brief_enabled: bool = True
    brief_weekday: int = Field(default=0, ge=0, le=6)
    alert_shortfall: bool = True
    alert_overdue: bool = True
    # What the owner manages here (Connect screen / Settings). The demo default is "both".
    # Left out of a PUT, it keeps the stored value (other settings forms don't send it).
    account_type: AccountType | None = None

    @field_validator("vat_number")
    @classmethod
    def _vat(cls, v: str) -> str:
        v = v.replace(" ", "").upper()
        if v and not _VAT.match(v):
            raise ValueError("Cyprus VAT numbers look like CY12345678X")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        if v and not _EMAIL.match(v):
            raise ValueError("Not a valid email address")
        return v.lower()


class ProfileOut(ProfileIn):
    # Output is never re-validated strictly: defaults may come from the demo scenario.
    model_config = ConfigDict(from_attributes=True)

    account_type: AccountType = "both"
    name_el: str = ""
    saved: bool = False  # False until the owner saves the profile once
    updated_at: datetime | None = None


class ConsentDetails(BaseModel):
    connected: bool
    provider: str | None = None
    status: str | None = None
    subscription_id_masked: str | None = None
    account_ids: list[str] = []
    granted_at: datetime | None = None
    expires_at: datetime | None = None
    days_left: int | None = None
    valid_days: int = CONSENT_VALID_DAYS
    max_payments: int = CONSENT_MAX_PAYMENTS
    max_amount_cents: int = CONSENT_MAX_AMOUNT_CENTS
    mock_mode: bool


def _current(db: Session) -> BusinessProfile | None:
    return db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()


def _defaults() -> dict[str, Any]:
    biz = build_scenario(get_settings().today()).business
    return {
        "name": biz["name"],
        "name_el": biz.get("name_el", ""),
        "owner_name": biz.get("owner", ""),
        "sector": biz.get("sector", "bakery"),
        "city": biz.get("city", "Nicosia"),
        "vat_number": biz.get("vat_number", ""),
    }


def _out(row: BusinessProfile | None) -> ProfileOut:
    defaults = _defaults()
    if row is None:
        return ProfileOut.model_construct(
            **{**ProfileIn.model_construct().model_dump(), **defaults, "account_type": "both"},
            saved=False,
            updated_at=None,
        )
    data = {f: getattr(row, f) for f in ProfileIn.model_fields}
    data["account_type"] = data["account_type"] or "both"
    # The Greek name only applies while the business keeps the scenario's name.
    name_el = defaults["name_el"] if row.name == defaults["name"] else ""
    return ProfileOut.model_construct(
        **data, name_el=name_el, saved=True, updated_at=row.updated_at
    )


def account_type(db: Session) -> str:
    """What the owner manages: business, personal or both (the default until they choose)."""
    row = _current(db)
    return (row.account_type if row is not None else None) or "both"


@router.get("/profile", response_model=ProfileOut)
def get_profile(db: DbDep) -> ProfileOut:
    return _out(_current(db))


@router.put("/profile", response_model=ProfileOut)
def put_profile(body: ProfileIn, db: DbDep) -> ProfileOut:
    row = _current(db)
    before = _out(row)
    new = body.model_dump()
    if new["account_type"] is None:
        new["account_type"] = before.account_type
    changed = [f for f, v in new.items() if getattr(before, f) != v]
    if row is None:
        row = BusinessProfile()
        db.add(row)
    for field, value in new.items():
        setattr(row, field, value)
    if changed or not before.saved:
        en = ", ".join(_LABELS[f][0] for f in changed)
        el = ", ".join(_LABELS[f][1] for f in changed)
        audit.record(
            db,
            actor="user",
            action="profile.updated",
            entity_type="business_profile",
            summary=f"Updated business settings: {en}" if changed else "Saved business settings",
            summary_el=f"Ενημέρωση ρυθμίσεων: {el}" if changed else "Αποθήκευση ρυθμίσεων",
            details={
                "fields": changed,
                "changes": {
                    f: {"from": getattr(before, f), "to": new[f]}
                    for f in changed
                    if f not in _PERSONAL
                },
            },
        )
    db.commit()
    db.refresh(row)
    return _out(row)


def _mask(subscription_id: str) -> str:
    if len(subscription_id) <= 8:
        return "•" * len(subscription_id)
    return f"{subscription_id[:4]}{'•' * 6}{subscription_id[-4:]}"


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


@router.get("/profile/consent", response_model=ConsentDetails)
def consent(db: DbDep) -> ConsentDetails:
    """What the business granted the bank connection, in terms the Settings page can explain."""
    mock = get_settings().mock_mode
    conn = latest_connection(db)
    if conn is None:
        return ConsentDetails(connected=False, mock_mode=mock)
    granted = _aware(conn.created_at)
    expires = granted + timedelta(days=CONSENT_VALID_DAYS)
    return ConsentDetails(
        connected=conn.status == ConsentStatus.ACTIVE,
        provider=conn.provider,
        status=conn.status,
        subscription_id_masked=_mask(conn.subscription_id),
        account_ids=list(conn.account_ids or []),
        granted_at=granted,
        expires_at=expires,
        days_left=max(0, (expires - datetime.now(UTC)).days),
        mock_mode=mock,
    )


@router.post("/profile/export")
def export(db: DbDep) -> JSONResponse:
    """Everything Pyxis stores about the business, as one JSON file (no bank tokens exist)."""
    conn = latest_connection(db)
    proposals = db.scalars(select(Proposal).order_by(Proposal.id)).all()
    entries = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    data = {
        "exported_at": datetime.now(UTC).isoformat(),
        "profile": _out(_current(db)).model_dump(mode="json"),
        "bank_connection": None
        if conn is None
        else {
            "provider": conn.provider,
            "status": conn.status,
            "subscription_id": _mask(conn.subscription_id),
            "account_ids": conn.account_ids,
            "created_at": conn.created_at.isoformat(),
        },
        "proposals": [
            {
                c: (v.isoformat() if isinstance(v, datetime) else v)
                for c in (
                    "id",
                    "agent",
                    "kind",
                    "status",
                    "title",
                    "rationale",
                    "impact_cents",
                    "payload",
                    "result",
                    "created_at",
                    "decided_at",
                    "executed_at",
                )  # fmt: skip
                for v in [getattr(p, c)]
            }
            for p in proposals
        ],
        "audit_log": [
            {
                "id": e.id,
                "created_at": e.created_at.isoformat(),
                "actor": e.actor,
                "action": e.action,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "summary": e.summary,
                "details": e.details,
            }
            for e in entries
        ],
    }
    audit.record(
        db,
        actor="user",
        action="profile.exported",
        entity_type="business_profile",
        summary="Downloaded a copy of the business data",
        summary_el="Λήψη αντιγράφου των δεδομένων της επιχείρησης",
    )
    db.commit()
    stamp = get_settings().today().isoformat()
    return JSONResponse(
        data,
        headers={"Content-Disposition": f'attachment; filename="pyxis-data-{stamp}.json"'},
    )
