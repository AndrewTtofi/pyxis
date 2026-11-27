"""The agents page: what each agent has done, the full proposal history and the reminders it wrote.

Read-only views over the same proposals the overview uses (orchestrator.list_proposals), so both
pages always agree. Running agents and approving/rejecting stay in routers/proposals.py.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents import orchestrator
from app.db import get_db
from app.models import Proposal
from app.routers.proposals import ProposalOut, _out

router = APIRouter(tags=["agents"])

DbDep = Annotated[Session, Depends(get_db)]

AgentName = Literal["collections", "payments", "compliance", "financing", "procurement", "funding"]
Status = Literal["proposed", "approved", "executed", "rejected", "failed"]
STATUSES: tuple[str, ...] = ("proposed", "approved", "executed", "rejected", "failed")


class StatusCounts(BaseModel):
    proposed: int = 0
    approved: int = 0
    executed: int = 0
    rejected: int = 0
    failed: int = 0


class AgentSummary(BaseModel):
    agent: str
    counts: StatusCounts
    # Sum of what executed proposals added to the lowest balance (at the time they were approved).
    added_cents: int
    # What the proposals still waiting for the owner would add, against the current plan.
    waiting_cents: int
    last_activity_at: datetime | None


class AgentsSummary(BaseModel):
    agents: list[AgentSummary]
    totals: StatusCounts
    added_cents: int
    waiting_cents: int
    last_activity_at: datetime | None


class AgentMessage(BaseModel):
    """A payment reminder the Collections agent wrote, as the customer receives it."""

    proposal_id: int
    status: str
    # draft: waiting for approval; outbox: approved and queued (no email provider in this build);
    # not_sent: dismissed or failed.
    delivery: Literal["draft", "outbox", "not_sent"]
    customer: str
    to: str | None
    language: str
    subject: str
    body: str
    pay_link: str
    invoice_number: str
    amount_cents: int
    due_date: str
    days_overdue: int
    created_at: datetime
    sent_at: datetime | None


def _last_activity(ps: list[Proposal]) -> datetime | None:
    stamps = [t for p in ps for t in (p.created_at, p.decided_at, p.executed_at) if t is not None]
    return max(stamps, default=None)


def _counts(ps: list[Proposal]) -> StatusCounts:
    counts = {s: 0 for s in STATUSES}
    for p in ps:
        if p.status in counts:
            counts[p.status] += 1
    return StatusCounts(**counts)


def _summary(agent: str, ps: list[Proposal]) -> AgentSummary:
    return AgentSummary(
        agent=agent,
        counts=_counts(ps),
        added_cents=sum(max(p.impact_cents, 0) for p in ps if p.status == "executed"),
        waiting_cents=sum(max(p.impact_cents, 0) for p in ps if p.status == "proposed"),
        last_activity_at=_last_activity(ps),
    )


@router.get("/agents/summary", response_model=AgentsSummary)
def agents_summary(db: DbDep) -> AgentsSummary:
    proposals = orchestrator.list_proposals(db)
    agents = [
        _summary(name, [p for p in proposals if p.agent == name]) for name in orchestrator.AGENTS
    ]
    return AgentsSummary(
        agents=agents,
        totals=_counts(proposals),
        added_cents=sum(a.added_cents for a in agents),
        waiting_cents=sum(a.waiting_cents for a in agents),
        last_activity_at=_last_activity(proposals),
    )


@router.get("/agents/history", response_model=list[ProposalOut])
def agents_history(
    db: DbDep,
    status: Annotated[Status | None, Query()] = None,
    agent: Annotated[AgentName | None, Query()] = None,
) -> list[ProposalOut]:
    """Every proposal, newest first, optionally filtered by status and agent."""
    proposals = [
        p
        for p in orchestrator.list_proposals(db)
        if (status is None or p.status == status) and (agent is None or p.agent == agent)
    ]
    return [_out(p) for p in sorted(proposals, key=lambda p: p.id, reverse=True)]


def _delivery(status: str) -> Literal["draft", "outbox", "not_sent"]:
    if status == "executed":
        return "outbox"
    if status in ("proposed", "approved"):
        return "draft"
    return "not_sent"


@router.get("/agents/messages", response_model=list[AgentMessage])
def agents_messages(db: DbDep) -> list[AgentMessage]:
    """Payment reminders, newest first: drafts waiting for approval and ones in the outbox."""
    messages = []
    for p in sorted(orchestrator.list_proposals(db), key=lambda p: p.id, reverse=True):
        email = p.payload.get("email")
        if p.kind != "collections.reminder" or not isinstance(email, dict):
            continue
        messages.append(
            AgentMessage(
                proposal_id=p.id,
                status=p.status,
                delivery=_delivery(p.status),
                customer=p.payload.get("customer", ""),
                to=(p.result or {}).get("to") or p.payload.get("customer_email"),
                language=p.payload.get("language", "en"),
                subject=email.get("subject", ""),
                body=email.get("body", ""),
                pay_link=p.payload.get("pay_link", ""),
                invoice_number=p.payload.get("invoice_number", ""),
                amount_cents=p.payload.get("amount_cents", 0),
                due_date=p.payload.get("due_date", ""),
                days_overdue=p.payload.get("days_overdue", 0),
                created_at=p.created_at,
                sent_at=p.executed_at if p.status == "executed" else None,
            )
        )
    return messages
