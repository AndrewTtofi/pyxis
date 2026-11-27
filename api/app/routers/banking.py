"""More Bank of Cyprus and Jinius operations (docs/ideas.md B2, B3, B4, B5, B7, J1).

- `GET /banking/suggestions`: what the agents suggest outside the dashboard plan
  (agents/banking.py):
  Jinius e-invoices for slow public customers (J1), electricity and water bills to pay (B2), the
  next payroll as one payment (B4), and holding a pending supplier batch when a customer is late
  (B5). Read only.
- `POST /banking/...`: the owner's tap on one suggestion. It is stored as the agent's proposal and
  approved in the same step (funds check -> bank -> audit), like every other proposal.
- `POST /banking/funds-check` (B3): "can the account cover X on this date?", without paying.
- `GET /banking/billers`, `GET /banking/loans` (B7): the bank's biller list and loan facts.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import funds
from app.agents import banking, orchestrator
from app.agents.base import Draft
from app.agents.orchestrator import ProposalError
from app.db import get_db
from app.forecast.engine import HORIZON_DAYS
from app.integrations.bank.base import BankClient, LoanFacts, UnsupportedOperation, UtilityBiller
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.routers.bank import _bank_error, active_connection
from app.routers.proposals import ProposalOut, _out

router = APIRouter(prefix="/banking", tags=["banking"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]


class Suggestion(BaseModel):
    key: str
    agent: str
    kind: str
    title: str
    title_el: str
    rationale: str
    rationale_el: str
    impact_cents: int
    path: str  # POST here to approve it
    payload: dict[str, Any]


class UtilityBill(BaseModel):
    bill_id: str
    label: str
    label_el: str
    biller_code: str
    biller_name: str
    bill_number: str
    amount_cents: int
    due_date: date
    status: str  # due | paid
    proposal_id: int | None = None
    bank_status: str | None = None
    path: str


class SuggestionsOut(BaseModel):
    einvoice: list[Suggestion]
    payroll: list[Suggestion]
    utilities: list[UtilityBill]
    holds: list[Suggestion]


class FundsIn(BaseModel):
    amount_cents: int = Field(gt=0, le=1_000_000_000)
    on_date: date | None = None


class FundsOut(BaseModel):
    available: bool
    amount_cents: int
    source: str  # bank (BoC funds check) | balance | none
    available_cents: int | None = None
    message: str
    message_el: str
    short_date: date | None = None
    short_balance_cents: int | None = None


def _bank_errors(e: Exception) -> HTTPException:
    if isinstance(e, BankApiError):
        return _bank_error(e)
    if isinstance(e, UnsupportedOperation):
        return HTTPException(status_code=409, detail=str(e))
    if isinstance(e, ProposalError):
        return HTTPException(status_code=e.status_code, detail=e.detail)
    raise e


def _public(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if not k.startswith("_")}


async def _ctx(db: Session, bank: BankClient, jinius: JiniusClient):
    conn = active_connection(db)
    try:
        return await orchestrator.build_context(db, bank, jinius, conn.subscription_id)
    except BankApiError as e:
        raise _bank_error(e) from e


def _suggestion(ctx, d: Draft, path: str) -> Suggestion:
    return Suggestion(
        key=d.dedupe_key,
        agent=d.agent,
        kind=d.kind,
        title=d.title,
        title_el=d.title_el,
        rationale=d.rationale,
        rationale_el=d.rationale_el,
        impact_cents=orchestrator.simulate_impact(ctx, d.adjustments),
        path=path,
        payload=_public(d.payload),
    )


@router.get("/suggestions", response_model=SuggestionsOut)
async def suggestions(db: DbDep, bank: BankDep, jinius: JiniusDep) -> SuggestionsOut:
    ctx = await _ctx(db, bank, jinius)
    return SuggestionsOut(
        einvoice=[
            _suggestion(ctx, d, f"/banking/einvoice/{d.payload['invoice_id']}")
            for d in banking.einvoice_drafts(ctx)
        ],
        payroll=[
            _suggestion(ctx, d, f"/banking/payroll/{d.payload['execution_date']}")
            for d in banking.payroll_drafts(ctx)
        ],
        utilities=[
            UtilityBill(**b, path=f"/banking/utilities/{b['bill_id']}/pay")
            for b in banking.utility_bills(ctx)
        ],
        holds=[
            _suggestion(ctx, d, f"/banking/hold/{d.payload['batch_proposal_id']}")
            for d in banking.hold_drafts(ctx)
        ],
    )


async def _act(db: Session, bank: BankClient, jinius: JiniusClient, draft: Draft | None):
    if draft is None:
        raise HTTPException(status_code=404, detail="Nothing to do for this item any more")
    conn = active_connection(db)
    try:
        p = await orchestrator.create_and_approve(db, draft, bank, jinius, conn.subscription_id)
    except (BankApiError, UnsupportedOperation, ProposalError) as e:
        raise _bank_errors(e) from e
    if p.status == "failed":
        raise HTTPException(status_code=502, detail=(p.result or {}).get("error", "Failed"))
    return _out(p)


@router.post("/einvoice/{invoice_id}", response_model=ProposalOut)
async def send_einvoice(invoice_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep):
    """J1: send this public customer's invoice through Jinius e-invoicing (after the tap)."""
    ctx = await _ctx(db, bank, jinius)
    draft = next(
        (d for d in banking.einvoice_drafts(ctx) if d.payload["invoice_id"] == invoice_id), None
    )
    return await _act(db, bank, jinius, draft)


@router.post("/utilities/{bill_id}/pay", response_model=ProposalOut)
async def pay_utility(bill_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep):
    """B2: pay this electricity or water bill with Bank of Cyprus on its due date."""
    ctx = await _ctx(db, bank, jinius)
    bill = next(
        (b for b in banking.utility_bills(ctx) if b["bill_id"] == bill_id and b["status"] == "due"),
        None,
    )
    return await _act(db, bank, jinius, banking.utility_draft(ctx, bill) if bill else None)


@router.post("/payroll/{on_date}", response_model=ProposalOut)
async def pay_payroll(on_date: date, db: DbDep, bank: BankDep, jinius: JiniusDep):
    """B4: pay the payroll due on this date as one Bank of Cyprus payroll payment."""
    ctx = await _ctx(db, bank, jinius)
    day_ = on_date.isoformat()
    draft = next(
        (d for d in banking.payroll_drafts(ctx) if d.payload["execution_date"] == day_), None
    )
    return await _act(db, bank, jinius, draft)


@router.post("/hold/{batch_proposal_id}", response_model=ProposalOut)
async def hold_batch(batch_proposal_id: int, db: DbDep, bank: BankDep, jinius: JiniusDep):
    """B5: cancel the pending supplier batch at the bank and propose it a week later."""
    ctx = await _ctx(db, bank, jinius)
    drafts = banking.hold_drafts(ctx)
    draft = next((d for d in drafts if d.payload["batch_proposal_id"] == batch_proposal_id), None)
    return await _act(db, bank, jinius, draft)


@router.post("/funds-check", response_model=FundsOut)
async def funds_check(body: FundsIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> FundsOut:
    """B3: can the business account cover this amount (today, or on a date in the forecast)?"""
    ctx = await _ctx(db, bank, jinius)
    on = body.on_date or ctx.inputs.today
    if not ctx.inputs.today <= on <= ctx.inputs.today + timedelta(days=HORIZON_DAYS - 1):
        raise HTTPException(status_code=422, detail="Pick a date in the next 90 days")
    try:
        check = await funds.guard(
            bank,
            ctx.subscription_id,
            ctx.inputs.account.account_id,
            [funds.Payment(body.amount_cents, on)],
            ctx.forecast,
        )
    except funds.FundsError as e:
        bank_part = e.check.get("bank") or {}
        short = e.check.get("forecast") or {}
        return FundsOut(
            available=False,
            amount_cents=body.amount_cents,
            source=bank_part.get("source", "none"),
            available_cents=bank_part.get("available_cents"),
            message=e.en,
            message_el=e.el,
            short_date=short.get("date"),
            short_balance_cents=short.get("balance_cents"),
        )
    except (BankApiError, UnsupportedOperation) as e:
        raise _bank_errors(e) from e
    bank_part = check["bank"]
    return FundsOut(
        available=True,
        amount_cents=body.amount_cents,
        source=bank_part.get("source", "none"),
        available_cents=bank_part.get("available_cents"),
        message="Yes: the account covers it, and your balance stays above zero afterwards.",
        message_el="Ναι: ο λογαριασμός το καλύπτει και το υπόλοιπό σας μένει πάνω από το μηδέν.",
    )


@router.get("/billers", response_model=list[UtilityBiller])
async def billers(db: DbDep, bank: BankDep) -> list[UtilityBiller]:
    conn = active_connection(db)
    try:
        return await bank.list_utility_billers(conn.subscription_id)
    except (BankApiError, UnsupportedOperation) as e:
        raise _bank_errors(e) from e


@router.get("/loans", response_model=list[LoanFacts])
async def loans(db: DbDep, bank: BankDep) -> list[LoanFacts]:
    """B7: the business's existing Bank of Cyprus loans, from the loan accounts themselves."""
    conn = active_connection(db)
    try:
        return await bank.list_loans(conn.subscription_id)
    except BankApiError as e:
        raise _bank_error(e) from e
