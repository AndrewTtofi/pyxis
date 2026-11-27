"""Runs the agents, simulates each proposal's effect on the cash gap, and handles
approve -> execute -> audit. Single-tenant, synchronous: simple and demo-safe."""

from __future__ import annotations

import logging
from dataclasses import asdict
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import audit
from app.agents.base import AdjustmentSpec, Agent, Context, Draft
from app.agents.collections import CollectionsAgent
from app.agents.compliance import ComplianceAgent
from app.agents.financing import FinancingAgent
from app.agents.payments import PaymentsAgent
from app.agents.procurement import ProcurementAgent
from app.config import get_settings
from app.forecast import service
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.jinius.base import JiniusClient
from app.models import PlanAdjustment, Proposal, utcnow

# The Procurement agent is listed (Agents page) but never proposes: its output is /offers/savings.
AGENTS: dict[str, Agent] = {
    a.name: a
    for a in (
        CollectionsAgent(),
        PaymentsAgent(),
        ComplianceAgent(),
        FinancingAgent(),
        ProcurementAgent(),
    )
}
ACTION_AGENTS = ("collections", "payments", "compliance")
OPEN = ("proposed", "approved", "executed")


log = logging.getLogger(__name__)


def public_error(e: Exception) -> str:
    """What the owner (and the audit log) sees; bank URLs and response bodies stay in server logs."""
    if isinstance(e, BankApiError):
        return f"Bank of Cyprus rejected the request (HTTP {e.status})"
    return "Something went wrong while carrying this out"


class ProposalError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


async def build_context(
    db: Session, bank: BankClient, jinius: JiniusClient, subscription_id: str
) -> Context:
    inputs = await service.gather(subscription_id, bank, jinius)
    adj = service.agent_adjustments(db, inputs)
    return Context(
        db=db,
        settings=get_settings(),
        bank=bank,
        jinius=jinius,
        subscription_id=subscription_id,
        inputs=inputs,
        adjustments=adj,
        forecast=service.run(inputs, adj),
    )


def simulate_impact(ctx: Context, specs: list[AdjustmentSpec]) -> int:
    """How much the lowest balance improves if these adjustments are applied."""
    if not specs:
        return 0
    adj = service.copy_adjustments(ctx.adjustments)
    for s in specs:
        service.apply_adjustment(adj, s.kind, s.ref_id, s.on_date, s.amount_cents, s.label)
    return service.run(ctx.inputs, adj).lowest_balance_cents - ctx.forecast.lowest_balance_cents


def _specs(p: Proposal) -> list[AdjustmentSpec]:
    return [
        AdjustmentSpec(
            kind=a["kind"],
            ref_id=a.get("ref_id"),
            on_date=date.fromisoformat(a["on_date"]) if a.get("on_date") else None,
            amount_cents=a.get("amount_cents", 0),
            label=a.get("label", ""),
        )
        for a in p.payload.get("_adjustments", [])
    ]


def _store(db: Session, d: Draft, impact: int) -> Proposal:
    specs = [
        {**asdict(s), "on_date": s.on_date.isoformat() if s.on_date else None}
        for s in d.adjustments
    ]
    p = Proposal(
        agent=d.agent,
        kind=d.kind,
        status="proposed",
        title=d.title,
        title_el=d.title_el,
        rationale=d.rationale,
        rationale_el=d.rationale_el,
        impact_cents=impact,
        payload={**d.payload, "_adjustments": specs},
        dedupe_key=d.dedupe_key,
    )
    db.add(p)
    db.flush()
    audit.record(
        db,
        actor=f"agent:{d.agent}",
        action="proposal.created",
        entity_type="proposal",
        entity_id=str(p.id),
        summary=f"Proposed: {d.title}",
        summary_el=f"Πρόταση: {d.title_el}",
        details={"kind": d.kind, "impact_cents": impact},
    )
    return p


async def run_agents(
    db: Session, bank: BankClient, jinius: JiniusClient, subscription_id: str
) -> list[Proposal]:
    ctx = await build_context(db, bank, jinius, subscription_id)
    existing = {p.dedupe_key: p for p in db.scalars(select(Proposal)).all()}

    for name in ACTION_AGENTS:
        for draft in AGENTS[name].propose(ctx):
            prev = existing.get(draft.dedupe_key)
            # Failed proposals are not re-proposed automatically: a payment that failed may still
            # have reached the bank, so it needs a manual status check first.
            if prev and prev.status in OPEN + ("rejected", "failed"):
                continue
            existing[draft.dedupe_key] = _store(db, draft, simulate_impact(ctx, draft.adjustments))

    # Refresh the impact of everything still waiting, against the current plan.
    pending = [p for p in existing.values() if p.status == "proposed"]
    for p in pending:
        if p.agent != "financing":
            p.impact_cents = simulate_impact(ctx, _specs(p))

    # Financing comes last: only once the owner has acted on everything that helps.
    helpful_pending = [p for p in pending if p.agent != "financing" and p.impact_cents > 0]
    offers = FinancingAgent().propose(ctx) if not helpful_pending else []
    offer_keys = {d.dedupe_key for d in offers}
    for p in pending:
        if p.agent == "financing" and p.dedupe_key not in offer_keys:
            p.status = "expired"
    for d in offers:
        if d.dedupe_key not in existing:
            existing[d.dedupe_key] = _store(db, d, simulate_impact(ctx, d.adjustments))

    db.commit()
    return list_proposals(db)


def list_proposals(db: Session) -> list[Proposal]:
    return list(
        db.scalars(
            select(Proposal).where(Proposal.status != "expired").order_by(Proposal.id.asc())
        ).all()
    )


async def approve(
    db: Session, proposal_id: int, bank: BankClient, jinius: JiniusClient, subscription_id: str
) -> Proposal:
    p = db.get(Proposal, proposal_id)
    if p is None:
        raise ProposalError(404, "Proposal not found")
    # Atomic transition: two concurrent approvals can't both execute.
    claimed = db.execute(
        update(Proposal)
        .where(Proposal.id == proposal_id, Proposal.status == "proposed")
        .values(status="approved", decided_at=utcnow())
    ).rowcount
    if claimed != 1:
        db.rollback()
        db.refresh(p)
        raise ProposalError(409, f"Proposal is already {p.status}")
    db.refresh(p)
    audit.record(
        db,
        actor="user",
        action="proposal.approved",
        entity_type="proposal",
        entity_id=str(p.id),
        summary=f"Approved: {p.title}",
        summary_el=f"Εγκρίθηκε: {p.title_el}",
    )
    db.commit()

    ctx = await build_context(db, bank, jinius, subscription_id)
    try:
        result = await AGENTS[p.agent].execute(ctx, p.kind, p.payload)
    except Exception as e:  # noqa: BLE001 - any failure is recorded and shown to the owner
        log.exception("Executing proposal %s failed", p.id)
        message = public_error(e)
        p.status, p.result = "failed", {"error": message}
        audit.record(
            db,
            actor=f"agent:{p.agent}",
            action="proposal.failed",
            entity_type="proposal",
            entity_id=str(p.id),
            summary=f"Failed: {p.title}",
            summary_el=f"Απέτυχε: {p.title_el}",
            details={"error": message},
        )
        db.commit()
        return p

    for s in _specs(p):
        db.add(
            PlanAdjustment(
                kind=s.kind,
                ref_id=s.ref_id,
                on_date=s.on_date,
                amount_cents=s.amount_cents,
                label=s.label,
                proposal_id=p.id,
            )
        )
    p.status, p.result, p.executed_at = "executed", result, utcnow()
    audit.record(
        db,
        actor=f"agent:{p.agent}",
        action=f"{p.kind}.executed",
        entity_type="proposal",
        entity_id=str(p.id),
        summary=f"Done: {p.title}",
        summary_el=f"Ολοκληρώθηκε: {p.title_el}",
        details=result,
    )
    db.commit()
    await run_agents(db, bank, jinius, subscription_id)
    db.refresh(p)
    return p


def reject(db: Session, proposal_id: int) -> Proposal:
    p = db.get(Proposal, proposal_id)
    if p is None:
        raise ProposalError(404, "Proposal not found")
    claimed = db.execute(
        update(Proposal)
        .where(Proposal.id == proposal_id, Proposal.status == "proposed")
        .values(status="rejected", decided_at=utcnow())
    ).rowcount
    if claimed != 1:
        db.rollback()
        db.refresh(p)
        raise ProposalError(409, f"Proposal is already {p.status}")
    db.refresh(p)
    audit.record(
        db,
        actor="user",
        action="proposal.rejected",
        entity_type="proposal",
        entity_id=str(p.id),
        summary=f"Dismissed: {p.title}",
        summary_el=f"Απορρίφθηκε: {p.title_el}",
    )
    db.commit()
    return p
