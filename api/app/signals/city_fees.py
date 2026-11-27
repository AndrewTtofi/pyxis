# ruff: noqa: E501  (bilingual prose templates)
"""What you owe the city: Nicosia Municipality's yearly fees and taxes as upcoming payments.

Which charges exist, how they're paid and the 2025 deadlines are from public sources (cited in
api/data/nicosia_municipal_fees.json); the amounts for the demo business and household are
estimates. Payment status comes from the audit log (`city.fee.pay`), so it needs no table and a
demo reset clears it.

The fees are NOT added to the 90-day forecast: the 2027 bills fall due after the horizon (and
the 2026 bills are settled in the demo story), so the forecast and the demo numbers stay exactly
as they are. docs/smart-nicosia.md explains the choice.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data import load_data
from app.forecast.engine import HORIZON_DAYS
from app.models import AuditLog

Payer = Literal["business", "household"]
Method = Literal["boc", "jcc"]
Status = Literal["due", "scheduled", "link"]
PAY_ACTION = "city.fee.pay"


class FeePayment(BaseModel):
    method: Method
    reference: str
    execution_date: date | None  # BoC: scheduled for the due date
    pay_url: str | None  # JCC card link
    at: str  # when it was approved (ISO timestamp)


class FeeItem(BaseModel):
    id: str
    payer: Payer
    kind: str  # refuse | licence | professional_tax
    period: str
    name: str
    basis: str
    amount_cents: int
    estimate: bool
    due: date
    days_left: int
    inside_horizon: bool  # due inside the 90-day forecast window
    in_forecast: bool  # always False: city fees are shown here, not in the forecast
    status: Status
    payment: FeePayment | None


class NotOwed(BaseModel):
    id: str
    name: str
    reason: str


class Fact(BaseModel):
    id: str
    text: str
    source: str
    url: str


class FeesOut(BaseModel):
    today: date
    lang: str
    payer: Payer
    horizon_end: date
    payee: str
    payee_account: str  # masked
    items: list[FeeItem]
    total_cents: int  # not yet paid or scheduled
    next_due: date | None
    not_owed: list[NotOwed]
    facts: list[Fact]
    due_note: str
    forecast_note: str


FORECAST_NOTE = {
    "en": "Not in your 90-day forecast: these bills fall due after it ends. Pyxis adds them once they come inside the window.",
    "el": "Δεν μπαίνουν στην πρόβλεψη 90 ημερών: λήγουν μετά το τέλος της. Η Pyxis τα προσθέτει όταν μπουν μέσα στο διάστημα.",
}


def fees_data() -> dict:
    return load_data("nicosia_municipal_fees.json")


def find_item(fee_id: str) -> dict | None:
    return next((i for i in fees_data()["items"] if i["id"] == fee_id), None)


def payments(db: Session) -> dict[str, FeePayment]:
    """The latest approved payment per fee, from the audit log."""
    rows = db.scalars(
        select(AuditLog).where(AuditLog.action == PAY_ACTION).order_by(AuditLog.id)
    ).all()
    out: dict[str, FeePayment] = {}
    for r in rows:
        d = r.details or {}
        if not r.entity_id or d.get("method") not in ("boc", "jcc"):
            continue
        out[r.entity_id] = FeePayment(
            method=d["method"],
            reference=str(d.get("reference", "")),
            execution_date=date.fromisoformat(d["execution_date"])
            if d.get("execution_date")
            else None,
            pay_url=d.get("pay_url"),
            at=r.created_at.isoformat() if r.created_at else "",
        )
    return out


def jcc_link(fee_id: str, amount_cents: int) -> str:
    """Nicosia Municipality's real JCCsmart biller page (the owner enters the bill there; JCC
    test mode with a pre-filled amount isn't wired up in the hackathon build)."""
    return fees_data()["payee"]["jccsmart"]


def _pick(row: dict, key: str, lang: str) -> str:
    return row.get(f"{key}_el", row[key]) if lang == "el" else row[key]


def mask(iban: str) -> str:
    return f"{iban[:2]}•• •••• {iban[-4:]}"


def build(today: date, payer: Payer, lang: str, paid: dict[str, FeePayment]) -> FeesOut:
    data = fees_data()
    horizon_end = today + timedelta(days=HORIZON_DAYS - 1)
    items: list[FeeItem] = []
    for row in data["items"]:
        if row["payer"] != payer:
            continue
        due = date.fromisoformat(row["due"])
        if due < today:
            continue
        p = paid.get(row["id"])
        items.append(
            FeeItem(
                id=row["id"],
                payer=row["payer"],
                kind=row["kind"],
                period=row["period"],
                name=_pick(row, "name", lang),
                basis=_pick(row, "basis", lang),
                amount_cents=row["amount_cents"],
                estimate=True,
                due=due,
                days_left=(due - today).days,
                inside_horizon=due <= horizon_end,
                in_forecast=False,
                status="due" if p is None else ("scheduled" if p.method == "boc" else "link"),
                payment=p,
            )
        )
    items.sort(key=lambda i: (i.due, i.id))
    open_items = [i for i in items if i.status != "scheduled"]
    return FeesOut(
        today=today,
        lang=lang,
        payer=payer,
        horizon_end=horizon_end,
        payee=_pick(data["payee"], "name", lang),
        payee_account=mask(data["payee"]["iban"]),
        items=items,
        total_cents=sum(i.amount_cents for i in open_items),
        next_due=min((i.due for i in open_items), default=None),
        not_owed=[
            NotOwed(id=n["id"], name=_pick(n, "name", lang), reason=_pick(n, "reason", lang))
            for n in data["not_owed"]
        ],
        facts=[
            Fact(
                id=f["id"],
                text=f["el"] if lang == "el" else f["en"],
                source=f["source"],
                url=f["url"],
            )
            for f in data["facts"]
        ],
        due_note=data["due_note"]["el" if lang == "el" else "en"],
        forecast_note=FORECAST_NOTE["el" if lang == "el" else "en"],
    )
