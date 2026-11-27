"""Growth plan: grow out of the seasonal squeeze, not just bridge it.

GET works the plan out from the account history (read only). POST /apply records an application
for a Bank of Cyprus business banker to follow up; it never changes the forecast, the agents' plan
or the working-capital (bridge) offer. All figures are indicative; the lending decision is the
bank's.
"""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.agents.financing import APR as BRIDGE_APR
from app.agents.financing import TERM_MONTHS as BRIDGE_TERM
from app.agents.text import eur
from app.db import get_db
from app.forecast import service
from app.growth import counter as counter_spots
from app.growth.path import PathPoint, Why, build_path, busiest_month
from app.growth.plan import (
    ALL_LEVERS,
    LEVERS,
    Assumptions,
    Bridge,
    GrowthPlan,
    LeverId,
    Loan,
    Summary,
    WinWin,
    build_plan,
)
from app.growth.savings import supplier_savings
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.models import GrowthState
from app.routers.bank import _bank_error, active_connection
from app.routers.financing import _latest_offer, round_up, schedule

router = APIRouter(prefix="/financing/growth", tags=["financing"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]


async def _inputs(db: Session, bank: BankClient, jinius: JiniusClient) -> service.Inputs:
    conn = active_connection(db)
    try:
        return await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e


async def _plan(db: Session, bank: BankClient, jinius: JiniusClient, a: Assumptions) -> GrowthPlan:
    return await _plan_for(db, await _inputs(db, bank, jinius), a)


async def _plan_for(db: Session, inputs: service.Inputs, a: Assumptions) -> GrowthPlan:
    # The bridge for February, exactly as the Financing page shows it: the offer if there is one,
    # otherwise the loan the gap would need. Read only.
    offer = _latest_offer(db)
    if offer is not None:
        amount = int((offer.result or {}).get("amount_cents", offer.payload["amount_cents"]))
    else:
        rows = service.active_adjustments(db)
        adj = service.adjustments_from_rows(
            inputs, [r for r in rows if r.kind not in ("financing", "financing_repayment")]
        )
        amount = round_up(service.run(inputs, adj).gap_cents)
    payout = inputs.today + timedelta(days=1)
    bridge = (
        Bridge(
            amount_cents=amount,
            interest_cents=sum(
                r.interest_cents for r in schedule(amount, BRIDGE_APR, BRIDGE_TERM, payout)
            ),
        )
        if amount
        else None
    )
    return build_plan(
        today=inputs.today,
        history=inputs.history,
        bills=inputs.bills,
        assumptions=a,
        savings=await supplier_savings(exclude_oven_service=a.include_oven),
        bridge=bridge,
        counter_spots=counter_spots.spots(),
    )


def _check_location(location: str) -> str:
    if location and counter_spots.spot(location) is None:
        raise HTTPException(status_code=422, detail="Unknown counter location")
    return location


@router.get("", response_model=GrowthPlan)
async def get_growth(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    oven_uplift_pct: Annotated[float, Query(ge=0, le=30)] = 8.0,
    marketplace_month_cents: Annotated[int, Query(ge=0, le=1_000_000)] = 90_000,
    include_oven: bool = True,
    include_marketplace: bool = True,
    include_suppliers: bool = True,
    include_counter: bool = False,  # optional lever (city data): off unless switched on
    counter_location: Annotated[str, Query(max_length=40)] = "",
) -> GrowthPlan:
    return await _plan(
        db,
        bank,
        jinius,
        Assumptions(
            oven_uplift_pct=oven_uplift_pct,
            marketplace_month_cents=marketplace_month_cents,
            include_oven=include_oven,
            include_marketplace=include_marketplace,
            include_suppliers=include_suppliers,
            include_counter=include_counter,
            counter_location=_check_location(counter_location),
        ),
    )


# --- Application ---------------------------------------------------------------------------
class ApplyIn(BaseModel):
    levers: list[LeverId] = Field(min_length=1, max_length=4)
    oven_uplift_pct: float = Field(default=8.0, ge=0, le=30)
    marketplace_month_cents: int = Field(default=90_000, ge=0, le=1_000_000)
    counter_location: str = Field(default="", max_length=40)

    @field_validator("levers")
    @classmethod
    def _unique(cls, v: list[LeverId]) -> list[LeverId]:
        return [lv for lv in ALL_LEVERS if lv in v]


class Application(BaseModel):
    ref: str
    status: Literal["submitted"]
    submitted_at: datetime
    levers: list[LeverId]
    loan_amount_cents: int
    monthly_cents: int
    gain_year_cents: int
    net_year_cents: int
    message: str
    message_el: str
    counter_location: str | None = None  # only with the optional "counter" lever
    lender_pack: str | None = None  # B9: the lender pack PDF sent with the application


def _state(db: Session) -> GrowthState | None:
    return db.scalars(select(GrowthState).order_by(GrowthState.id).limit(1)).first()


@router.get("/application", response_model=Application | None)
def get_application(db: DbDep) -> Application | None:
    row = _state(db)
    data: dict[str, Any] = (row.data or {}).get("application") if row else None
    return Application.model_validate(data) if data else None


@router.post("/apply", response_model=Application)
async def apply(body: ApplyIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> Application:
    plan = await _plan(
        db,
        bank,
        jinius,
        Assumptions(
            oven_uplift_pct=body.oven_uplift_pct,
            marketplace_month_cents=body.marketplace_month_cents,
            include_oven="oven" in body.levers,
            include_marketplace="marketplace" in body.levers,
            include_suppliers="suppliers" in body.levers,
            include_counter="counter" in body.levers,
            counter_location=_check_location(body.counter_location),
        ),
    )
    today: date = plan.today
    app_ = Application(
        ref=f"GRW-{today:%y%m%d}-{secrets.token_hex(2).upper()}",
        status="submitted",
        submitted_at=datetime.now(UTC),
        levers=body.levers,
        loan_amount_cents=plan.loan.amount_cents,
        monthly_cents=plan.loan.monthly_cents,
        gain_year_cents=plan.summary.gain_year_cents,
        net_year_cents=plan.summary.net_year_cents,
        lender_pack="/reports/pdf?kind=lender",
        counter_location=(body.counter_location or counter_spots.default_id())
        if "counter" in body.levers
        else None,
        message=(
            "Application sent. A Bank of Cyprus business banker will call you "
            "within 2 working days."
        ),
        message_el=(
            "Η αίτηση στάλθηκε. Ένας σύμβουλος επιχειρήσεων της Τράπεζας Κύπρου θα σας τηλεφωνήσει "
            "μέσα σε 2 εργάσιμες μέρες."
        ),
    )
    row = _state(db)
    if row is None:
        row = GrowthState(data={})
        db.add(row)
    row.data = {**(row.data or {}), "application": app_.model_dump(mode="json")}
    loan = f" with a {eur(plan.loan.amount_cents)} equipment loan" if plan.loan.amount_cents else ""
    loan_el = (
        f" με δάνειο εξοπλισμού {eur(plan.loan.amount_cents, 'el')}"
        if plan.loan.amount_cents
        else ""
    )
    audit.record(
        db,
        actor="user",
        action="growth.apply",
        entity_type="growth_application",
        entity_id=app_.ref,
        summary=f"Applied for the growth plan{loan}",
        summary_el=f"Αίτηση για το πλάνο ανάπτυξης{loan_el}",
        details={
            "levers": body.levers,
            "loan_amount_cents": plan.loan.amount_cents,
            "monthly_cents": plan.loan.monthly_cents,
            "gain_year_cents": plan.summary.gain_year_cents,
            "net_year_cents": plan.summary.net_year_cents,
            "oven_uplift_pct": body.oven_uplift_pct,
            "marketplace_month_cents": body.marketplace_month_cents,
            **({"counter_location": body.counter_location} if "counter" in body.levers else {}),
        },
    )
    db.commit()
    return app_


# --- The 12-month path for the overview -----------------------------------------------------
class GrowthPathOut(BaseModel):
    today: date
    horizon_end: date  # last day of the daily forecast; later points are monthly estimates
    points: list[PathPoint]
    plan_applied: bool  # the agents' plan has been approved
    bridge_applied: bool  # the working-capital (bridge) loan has been applied for
    application: Application | None  # the growth package application, if sent
    levers: list[LeverId]  # the levers the growth line counts
    summary: Summary
    loan: Loan
    win_win: WinWin
    why: Why


EXTRA_KINDS = ("financing", "financing_repayment", "one_off")


@router.get("/path", response_model=GrowthPathOut)
async def get_path(db: DbDep, bank: BankDep, jinius: JiniusDep) -> GrowthPathOut:
    """Month-end balances for 12 months: as it is, with Pyxis's plan, with the growth package."""
    inputs = await _inputs(db, bank, jinius)
    application = get_application(db)
    levers: list[LeverId] = application.levers if application else list(LEVERS)
    plan = await _plan_for(
        db,
        inputs,
        Assumptions(
            include_oven="oven" in levers,
            include_marketplace="marketplace" in levers,
            include_suppliers="suppliers" in levers,
            include_counter="counter" in levers,
            counter_location=(application.counter_location or "") if application else "",
        ),
    )

    rows = service.active_adjustments(db)
    as_is = service.run(inputs, service.baseline_adjustments(db, inputs))
    current = service.run(inputs, service.adjustments_from_db(db, inputs))
    horizon_end = date.fromisoformat(current.points[-1]["date"])

    def daily(points: list[dict]) -> dict[date, int]:
        return {date.fromisoformat(p["date"]): p["balance_cents"] for p in points}

    def extra(source: str | None) -> list[tuple[date, int]]:
        return [
            (r.on_date, r.amount_cents)
            for r in rows
            if r.kind in EXTRA_KINDS
            and r.on_date
            and r.on_date > horizon_end
            and (source is None or r.source == source)
        ]

    points = build_path(
        today=inputs.today,
        opening_cents=inputs.opening_balance_cents,
        horizon_end=horizon_end,
        as_is_daily=daily(as_is.points),
        plan_daily=daily(current.points),
        as_is_extra=extra("user"),
        plan_extra=extra(None),
        plan=plan,
        dip_date=as_is.lowest_date if as_is.gap_cents else None,
    )

    # Why February dips: the biggest bill near the low point, the VAT, and what customers owe.
    near = [
        b
        for b in inputs.bills
        if inputs.today <= b.due_date <= horizon_end
        and abs((b.due_date - as_is.lowest_date).days) <= 7
    ]
    big = max(near, key=lambda b: b.amount_cents, default=None)
    vat = as_is.vat or {}
    month, uplift = busiest_month()
    return GrowthPathOut(
        today=inputs.today,
        horizon_end=horizon_end,
        points=points,
        plan_applied=any(
            r.source == "agent" and r.kind not in ("financing", "financing_repayment") for r in rows
        ),
        bridge_applied=any(r.kind == "financing" for r in rows),
        application=application,
        levers=levers,
        summary=plan.summary,
        loan=plan.loan,
        win_win=plan.win_win,
        why=Why(
            busiest_month=month,
            busiest_month_uplift_pct=uplift,
            peak_share_pct=plan.baseline.peak_share_pct,
            big_bill_supplier=big.supplier_name if big else None,
            big_bill_cents=big.amount_cents if big else None,
            big_bill_date=big.due_date if big else None,
            vat_cents=vat.get("amount_cents"),
            vat_date=date.fromisoformat(vat["due"]) if vat.get("due") else None,
            overdue_cents=as_is.at_risk_cents,
        ),
    )
