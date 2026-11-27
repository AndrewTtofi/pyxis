"""90-day cash-flow forecast endpoint."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.forecast import service
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.models import BusinessProfile
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/forecast", tags=["forecast"])


class Point(BaseModel):
    date: date
    balance_cents: int
    baseline_cents: int
    inflow_cents: int
    outflow_cents: int


class EventOut(BaseModel):
    date: date
    amount_cents: int
    label: str
    category: str
    source: str


class Summary(BaseModel):
    today: date
    opening_balance_cents: int
    lowest_balance_cents: int
    lowest_date: date
    first_negative_date: date | None
    gap_cents: int
    baseline_lowest_cents: int
    baseline_lowest_date: date
    baseline_gap_cents: int
    at_risk_cents: int
    vat: dict | None
    # The owner's cash safety buffer (0 = none set) and the first day the balance is below it.
    buffer_cents: int = 0
    first_below_buffer_date: date | None = None


class SignalOut(BaseModel):
    id: str
    name: str
    name_el: str
    start: date
    end: date
    footfall_index: int
    uplift: float


class ForecastOut(BaseModel):
    summary: Summary
    signals: list[SignalOut]
    points: list[Point]
    events: list[EventOut]


def cash_buffer_cents(db: Session) -> int:
    """The owner's cash safety buffer from the business profile (0 when none is set)."""
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    return max(0, int(row.cash_buffer_cents or 0)) if row else 0


def first_below(points: list[dict], threshold_cents: int) -> date | None:
    """The first forecast day whose end-of-day balance is below `threshold_cents`."""
    for p in points:
        if p["balance_cents"] < threshold_cents:
            d = p["date"]
            return d if isinstance(d, date) else date.fromisoformat(d)
    return None


@router.get("", response_model=ForecastOut)
async def get_forecast(
    db: Annotated[Session, Depends(get_db)],
    bank: Annotated[BankClient, Depends(get_bank_client)],
    jinius: Annotated[JiniusClient, Depends(get_jinius_client)],
) -> ForecastOut:
    conn = active_connection(db)
    try:
        inputs = await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    adj = service.adjustments_from_db(db, inputs)
    current = service.run(inputs, adj)
    baseline = service.run(inputs, service.baseline_adjustments(db, inputs))
    buffer = cash_buffer_cents(db)

    points = [
        Point(
            date=p["date"],
            balance_cents=p["balance_cents"],
            baseline_cents=b["balance_cents"],
            inflow_cents=p["inflow_cents"],
            outflow_cents=p["outflow_cents"],
        )
        for p, b in zip(current.points, baseline.points, strict=True)
    ]
    # Individual card-sale days are noise in the event list; keep everything else.
    events = [
        EventOut(
            date=e.date,
            amount_cents=e.amount_cents,
            label=e.label,
            category=e.category,
            source=e.source,
        )
        for e in current.events
        if e.category not in ("card_sales", "cash_deposit")
    ]
    return ForecastOut(
        summary=Summary(
            today=inputs.today,
            opening_balance_cents=current.opening_balance_cents,
            lowest_balance_cents=current.lowest_balance_cents,
            lowest_date=current.lowest_date,
            first_negative_date=current.first_negative_date,
            gap_cents=current.gap_cents,
            baseline_lowest_cents=baseline.lowest_balance_cents,
            baseline_lowest_date=baseline.lowest_date,
            baseline_gap_cents=baseline.gap_cents,
            at_risk_cents=current.at_risk_cents,
            vat=current.vat,
            buffer_cents=buffer,
            first_below_buffer_date=first_below(current.points, buffer) if buffer > 0 else None,
        ),
        points=points,
        events=events,
        signals=[SignalOut(**vars(sig)) for sig in inputs.signals],
    )
