"""Agent proposals: list, run agents, approve (executes), reject. Plus a demo reset."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from app import audit, sources
from app.agents import orchestrator
from app.agents.orchestrator import ProposalError
from app.config import get_settings
from app.db import get_db
from app.integrations import factory
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.models import (
    AuditLog,
    BankConnection,
    BusinessProfile,
    GrowthState,
    GuidedPlan,
    InventoryState,
    JccOrder,
    JccState,
    JiniusState,
    LoanQuote,
    OffersState,
    PartnerItem,
    PersonalState,
    PlanAdjustment,
    Proposal,
    StaffState,
    TransactionCategory,
)
from app.routers.bank import _bank_error, active_connection

router = APIRouter(tags=["agents"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]


class ProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    agent: str
    kind: str
    status: str
    title: str
    title_el: str
    rationale: str
    rationale_el: str
    impact_cents: int
    payload: dict[str, Any]
    result: dict[str, Any]
    created_at: datetime
    decided_at: datetime | None
    executed_at: datetime | None


def _out(p: Proposal) -> ProposalOut:
    out = ProposalOut.model_validate(p)
    out.payload = {k: v for k, v in p.payload.items() if not k.startswith("_")}
    return out


def _raise(e: Exception) -> HTTPException:
    if isinstance(e, ProposalError):
        return HTTPException(status_code=e.status_code, detail=e.detail)
    if isinstance(e, BankApiError):
        return _bank_error(e)
    raise e


@router.get("/proposals", response_model=list[ProposalOut])
def list_proposals(db: DbDep) -> list[ProposalOut]:
    return [_out(p) for p in orchestrator.list_proposals(db)]


@router.post("/agents/run", response_model=list[ProposalOut])
async def run_agents(db: DbDep, bank: BankDep, jinius: JiniusDep) -> list[ProposalOut]:
    conn = active_connection(db)
    try:
        return [
            _out(p) for p in await orchestrator.run_agents(db, bank, jinius, conn.subscription_id)
        ]
    except BankApiError as e:
        raise _raise(e) from e


@router.post("/proposals/{proposal_id}/approve", response_model=ProposalOut)
async def approve(proposal_id: int, db: DbDep, bank: BankDep, jinius: JiniusDep) -> ProposalOut:
    conn = active_connection(db)
    try:
        return _out(await orchestrator.approve(db, proposal_id, bank, jinius, conn.subscription_id))
    except (ProposalError, BankApiError) as e:
        raise _raise(e) from e


@router.post("/proposals/{proposal_id}/reject", response_model=ProposalOut)
def reject(proposal_id: int, db: DbDep) -> ProposalOut:
    try:
        return _out(orchestrator.reject(db, proposal_id))
    except ProposalError as e:
        raise _raise(e) from e


@router.post("/demo/reset")
def reset_demo(db: DbDep) -> dict[str, str]:
    """Wipe connections, proposals, plan, personal and offers state and audit (demo story only:
    MOCK_MODE, or the sandbox with BOC_STORY=overlay)."""
    if not get_settings().demo_story:  # offline demo, or the sandbox with the demo story
        raise HTTPException(status_code=403, detail="Reset is only available with demo data")
    db.execute(text("SET LOCAL pyxis.allow_audit_delete = 'on'"))
    for model in (
        PlanAdjustment,
        Proposal,
        BankConnection,
        BusinessProfile,
        PersonalState,
        OffersState,
        GrowthState,
        InventoryState,
        GuidedPlan,  # guided plans (app/plans_guided)
        StaffState,
        TransactionCategory,  # categories the owner chose on All transactions
        JccOrder,
        JccState,
        JiniusState,
        PartnerItem,  # the partner queues (loan applications, Jinius items)
        LoanQuote,
        AuditLog,
    ):
        db.execute(delete(model))
    sources.clear_imports(db)  # uploaded statements too: back to the demo for both sides
    audit.record(
        db,
        actor="system",
        action="demo.reset",
        summary="Demo reset",
        summary_el="Επαναφορά επίδειξης",
    )
    db.commit()
    factory.get_bank_client.cache_clear()
    factory.get_jinius_client.cache_clear()
    factory.get_offers_provider.cache_clear()
    return {"status": "reset"}
