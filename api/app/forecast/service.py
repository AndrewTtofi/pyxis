"""Gathers forecast inputs from the integrations and the DB, and runs the engine.

Agents reuse `gather` + `run` to simulate what a proposal would do to the cash gap.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import metrics
from app.config import get_settings
from app.data import load_data
from app.forecast.engine import Adjustments, Forecast, build_forecast
from app.integrations.bank.base import Account, BankClient, Transaction
from app.integrations.bank.imported import ImportedBankClient
from app.integrations.jcc.service import received_cents
from app.integrations.jinius.base import Bill, Invoice, JiniusClient
from app.models import PlanAdjustment
from app.signals.smart_nicosia import Signal, daily_uplift, signals_for

HISTORY_DAYS = 183


@dataclass
class Inputs:
    today: date
    account: Account
    opening_balance_cents: int
    history: list[Transaction]
    invoices: list[Invoice]
    bills: list[Bill]
    vat_calendar: list[dict]
    revenue_uplift: dict[date, float] = field(default_factory=dict)
    signals: list[Signal] = field(default_factory=list)
    # True when the history is an uploaded statement (docs/own-data.md)
    imported: bool = False


async def gather(subscription_id: str, bank: BankClient, jinius: JiniusClient) -> Inputs:
    settings = get_settings()
    today = settings.today()
    imported = isinstance(bank, ImportedBankClient)
    accounts = await bank.list_accounts(subscription_id)
    if not accounts:
        raise HTTPException(status_code=409, detail="No bank account to forecast")
    account = next((a for a in accounts if a.type.upper() == "CURRENT"), accounts[0])
    balance = await bank.get_balance(subscription_id, account.account_id)
    history = await bank.list_transactions(
        subscription_id, account.account_id, today - timedelta(days=HISTORY_DAYS), today
    )
    signals = (
        signals_for(
            settings.business_sector, settings.business_city, today, today + timedelta(days=90)
        )
        # The footfall signal belongs to the demo bakery's sector and city.
        if settings.smart_city_signal and not imported
        else []
    )
    return Inputs(
        today=today,
        imported=imported,
        signals=signals,
        revenue_uplift=daily_uplift(signals),
        account=account,
        # + card payments received through JCC that the statement doesn't show yet (0 before any)
        opening_balance_cents=balance.current_cents + received_cents(jinius),
        history=history,
        invoices=await jinius.list_invoices(),
        bills=await jinius.list_bills(),
        vat_calendar=load_data("vat_calendar.json")["periods"],
    )


def active_adjustments(db: Session, source: str | None = None) -> list[PlanAdjustment]:
    """Active plan rows, oldest first (a later row for the same invoice or bill wins)."""
    stmt = select(PlanAdjustment).where(PlanAdjustment.active.is_(True))
    if source:
        stmt = stmt.where(PlanAdjustment.source == source)
    return list(db.scalars(stmt.order_by(PlanAdjustment.id.asc())).all())


def adjustments_from_rows(inputs: Inputs, rows: list[PlanAdjustment]) -> Adjustments:
    adj = Adjustments(revenue_uplift=dict(inputs.revenue_uplift))
    for row in rows:
        apply_adjustment(adj, row.kind, row.ref_id, row.on_date, row.amount_cents, row.label)
    return adj


def adjustments_from_db(db: Session, inputs: Inputs) -> Adjustments:
    """Everything the forecast must respect: Pyxis's executed plan and the owner's what-ifs."""
    return adjustments_from_rows(inputs, active_adjustments(db))


def agent_adjustments(db: Session, inputs: Inputs) -> Adjustments:
    """What the agents plan against: Pyxis's executed plan only, never the owner's what-ifs.

    What-ifs are hypothetical; they must not stop a reminder, hide a bill from the payment run or
    remove a financing offer for a gap that still exists in reality.
    """
    return adjustments_from_rows(inputs, active_adjustments(db, source="agent"))


def baseline_adjustments(db: Session, inputs: Inputs) -> Adjustments:
    """The forecast "without Pyxis's plan": keeps the owner's own what-ifs, drops agent moves."""
    return adjustments_from_rows(inputs, active_adjustments(db, source="user"))


def apply_adjustment(
    adj: Adjustments, kind: str, ref_id: str | None, on_date: date | None, amount: int, label: str
) -> Adjustments:
    if kind == "bill_date" and ref_id and on_date:
        adj.bill_dates[ref_id] = on_date
    elif kind == "collection" and ref_id and on_date:
        adj.collections[ref_id] = on_date
    elif kind == "financing" and on_date:
        adj.extra.append(
            (on_date, amount, label or "Bank of Cyprus working-capital loan", "financing")
        )
    elif kind == "financing_repayment" and on_date:
        adj.extra.append((on_date, amount, label or "Bank of Cyprus loan repayment", "financing"))
    elif kind == "loan" and on_date and amount:
        # An accepted smart loan (app/loans): payout, the purchase it paid, each repayment.
        adj.extra.append((on_date, amount, label or "Bank of Cyprus loan", "financing"))
    elif kind == "bill_paid" and ref_id:
        adj.paid_bills.add(ref_id)
    elif kind == "one_off" and on_date and amount:
        # An owner's what-if: a single extra payment in (positive) or out (negative).
        adj.extra.append((on_date, amount, label or "One-off", "one_off"))
    elif kind == "opportunity" and on_date and amount:
        # A Jinius order the owner took after Jinius approved it (app/opportunities).
        adj.extra.append((on_date, amount, label or "Jinius order", "opportunity"))
    elif kind == "revenue_uplift" and on_date:
        adj.revenue_uplift[on_date] = 1 + amount / 10_000  # amount in basis points
    return adj


def copy_adjustments(adj: Adjustments) -> Adjustments:
    return replace(
        adj,
        bill_dates=dict(adj.bill_dates),
        collections=dict(adj.collections),
        extra=list(adj.extra),
        revenue_uplift=dict(adj.revenue_uplift),
        paid_bills=set(adj.paid_bills),
    )


@metrics.timed_forecast
def run(inputs: Inputs, adj: Adjustments | None = None) -> Forecast:
    return build_forecast(
        today=inputs.today,
        opening_balance_cents=inputs.opening_balance_cents,
        history=inputs.history,
        invoices=inputs.invoices,
        bills=inputs.bills,
        vat_calendar=inputs.vat_calendar,
        adjustments=adj,
        imported=inputs.imported,
    )
