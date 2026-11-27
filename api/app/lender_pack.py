"""B9: gather the lender pack (growth plan, approved actions, existing loans, Jinius payment
history, 90-day audit trail) for `GET /reports/pdf?kind=lender`. Read only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.forecast import service
from app.growth.plan import ALL_LEVERS, LEVERS, Assumptions
from app.integrations.bank.base import BankClient
from app.integrations.jinius.base import InvoiceStatus
from app.models import AuditLog, GrowthState, Proposal
from app.reports_pdf.lender import AUDIT_ROWS, LenderPack

AUDIT_DAYS = 90


def application(db: Session) -> dict[str, Any] | None:
    row = db.scalars(select(GrowthState).order_by(GrowthState.id).limit(1)).first()
    return (row.data or {}).get("application") if row else None


async def build(
    db: Session, bank: BankClient, subscription_id: str, inputs: service.Inputs
) -> LenderPack:
    from app.routers.growth import _plan_for  # the plan exactly as the Financing page shows it

    app = application(db)
    levers = [lv for lv in ALL_LEVERS if lv in (app or {}).get("levers", LEVERS)]
    plan = await _plan_for(
        db,
        inputs,
        Assumptions(
            include_oven="oven" in levers,
            include_marketplace="marketplace" in levers,
            include_suppliers="suppliers" in levers,
            include_counter="counter" in levers,
            counter_location=(app or {}).get("counter_location") or "",
        ),
    )

    try:
        loans = await bank.list_loans(subscription_id)
    except Exception:  # noqa: BLE001 - the pack still renders without the loan pages' data
        loans = []

    actions = [
        {
            "date": (p.executed_at or p.created_at).date(),
            "title": p.title,
            "title_el": p.title_el,
            "impact_cents": p.impact_cents,
            "kind": p.kind,
        }
        for p in db.scalars(
            select(Proposal).where(Proposal.status == "executed").order_by(Proposal.executed_at)
        )
    ]

    customers: dict[str, dict[str, Any]] = {}
    delays: dict[str, list[int]] = {}
    for inv in inputs.invoices:
        cid = inv.customer_id or inv.customer_name
        c = customers.setdefault(
            cid,
            {"name": inv.customer_name, "type": inv.customer_type, "paid": 0, "on_time": 0,
             "late": 0, "delay": None, "open_cents": 0},
        )  # fmt: skip
        if inv.status == InvoiceStatus.PAID and inv.paid_date:
            late = (inv.paid_date - inv.due_date).days
            c["paid"] += 1
            c["on_time" if late <= 0 else "late"] += 1
            delays.setdefault(cid, []).append(max(0, late))
        elif inv.status in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE):
            c["open_cents"] += inv.amount_cents
    for cid, ds in delays.items():
        ds.sort()
        customers[cid]["delay"] = ds[len(ds) // 2]
    rows = sorted(customers.values(), key=lambda c: (-c["paid"], c["name"]))

    since = datetime.now(UTC) - timedelta(days=AUDIT_DAYS)
    total = db.scalar(
        select(func.count()).select_from(AuditLog).where(AuditLog.created_at >= since)
    )
    entries = db.scalars(
        select(AuditLog)
        .where(AuditLog.created_at >= since)
        .order_by(AuditLog.id.desc())
        .limit(AUDIT_ROWS)
    ).all()
    audit = [
        {
            "at": e.created_at,
            "actor": e.actor,
            "summary": e.summary,
            "summary_el": (e.details or {}).get("summary_el"),
        }
        for e in entries
    ]

    return LenderPack(
        application=app,
        levers=levers,
        loan_amount_cents=plan.loan.amount_cents,
        monthly_cents=plan.loan.monthly_cents,
        gain_year_cents=plan.summary.gain_year_cents,
        net_year_cents=plan.summary.net_year_cents,
        coverage=plan.summary.coverage,
        payback_months=plan.summary.payback_months,
        loans=loans,
        actions=actions,
        customers=rows,
        audit=audit,
        audit_total=total or 0,
    )
