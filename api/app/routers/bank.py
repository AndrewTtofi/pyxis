"""Bank connection (consent) and account data endpoints."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db
from app.integrations.bank.base import Account, Balance, BankClient, ConsentStatus, Transaction
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client
from app.models import BankConnection

router = APIRouter(prefix="/bank", tags=["bank"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]


class ConnectResponse(BaseModel):
    authorize_url: str
    subscription_id: str


class CallbackRequest(BaseModel):
    code: str
    subscription_id: str | None = None


class ConnectionOut(BaseModel):
    connected: bool
    status: str | None = None
    subscription_id: str | None = None
    account_count: int = 0
    mock_mode: bool


class AccountWithBalance(BaseModel):
    account: Account
    balance: Balance


def latest_connection(db: Session) -> BankConnection | None:
    return db.scalars(select(BankConnection).order_by(BankConnection.id.desc()).limit(1)).first()


def active_connection(db: Session) -> BankConnection:
    conn = latest_connection(db)
    if conn is None or conn.status != ConsentStatus.ACTIVE:
        raise HTTPException(status_code=409, detail="No active bank connection")
    return conn


def _bank_error(e: BankApiError) -> HTTPException:
    return HTTPException(status_code=502, detail=f"Bank API error (HTTP {e.status})")


@router.post("/connect", response_model=ConnectResponse)
async def connect(db: DbDep, bank: BankDep) -> ConnectResponse:
    try:
        req = await bank.create_consent(get_settings().boc_redirect_uri)
    except BankApiError as e:
        raise _bank_error(e) from e
    db.add(BankConnection(subscription_id=req.subscription_id, status=ConsentStatus.PENDING))
    audit.record(
        db,
        actor="user",
        action="bank.consent.requested",
        entity_type="bank_connection",
        entity_id=req.subscription_id,
        summary="Requested access to Bank of Cyprus accounts",
        summary_el="Αίτημα πρόσβασης στους λογαριασμούς της Τράπεζας Κύπρου",
    )
    db.commit()
    return ConnectResponse(authorize_url=req.authorize_url, subscription_id=req.subscription_id)


@router.post("/callback", response_model=ConnectionOut)
async def callback(body: CallbackRequest, db: DbDep, bank: BankDep) -> ConnectionOut:
    conn = None
    if body.subscription_id:
        conn = db.scalars(
            select(BankConnection)
            .where(BankConnection.subscription_id == body.subscription_id)
            .order_by(BankConnection.id.desc())
        ).first()
    conn = conn or latest_connection(db)
    if conn is None:
        raise HTTPException(status_code=404, detail="No pending bank connection")
    try:
        consent = await bank.complete_consent(conn.subscription_id, body.code)
    except BankApiError as e:
        raise _bank_error(e) from e
    conn.status = consent.status
    conn.account_ids = consent.account_ids
    audit.record(
        db,
        actor="user",
        action="bank.consent.granted",
        entity_type="bank_connection",
        entity_id=conn.subscription_id,
        summary=f"Granted access to {len(consent.account_ids)} account(s)",
        summary_el=f"Παραχώρηση πρόσβασης σε {len(consent.account_ids)} λογαριασμ(ούς)",
        details={"account_ids": consent.account_ids, "status": consent.status},
    )
    db.commit()
    return _connection_out(conn)


@router.get("/status", response_model=ConnectionOut)
def status(db: DbDep) -> ConnectionOut:
    return _connection_out(latest_connection(db))


@router.delete("/connection", response_model=ConnectionOut)
async def revoke(db: DbDep, bank: BankDep) -> ConnectionOut:
    conn = active_connection(db)
    try:
        await bank.revoke_consent(conn.subscription_id)
    except BankApiError as e:
        raise _bank_error(e) from e
    conn.status = ConsentStatus.REVOKED
    audit.record(
        db,
        actor="user",
        action="bank.consent.revoked",
        entity_type="bank_connection",
        entity_id=conn.subscription_id,
        summary="Revoked access to bank accounts",
        summary_el="Ανάκληση πρόσβασης στους τραπεζικούς λογαριασμούς",
    )
    db.commit()
    return _connection_out(conn)


@router.get("/accounts", response_model=list[AccountWithBalance])
async def accounts(db: DbDep, bank: BankDep) -> list[AccountWithBalance]:
    conn = active_connection(db)
    try:
        accts = await bank.list_accounts(conn.subscription_id)
        return [
            AccountWithBalance(
                account=a, balance=await bank.get_balance(conn.subscription_id, a.account_id)
            )
            for a in accts
        ]
    except BankApiError as e:
        raise _bank_error(e) from e


@router.get("/transactions", response_model=list[Transaction])
async def transactions(
    db: DbDep,
    bank: BankDep,
    account_id: str | None = None,
    days: Annotated[int, Query(ge=1, le=730)] = 180,
    limit: Annotated[int | None, Query(ge=1, le=5000)] = None,
) -> list[Transaction]:
    conn = active_connection(db)
    end = date.today()
    start = end - timedelta(days=days)
    try:
        ids = (
            [account_id]
            if account_id
            else [a.account_id for a in await bank.list_accounts(conn.subscription_id)]
        )
        txs: list[Transaction] = []
        for acc in ids:
            txs += await bank.list_transactions(conn.subscription_id, acc, start, end)
    except BankApiError as e:
        raise _bank_error(e) from e
    txs.sort(key=lambda t: t.posting_date, reverse=True)
    return txs[:limit] if limit else txs


def _connection_out(conn: BankConnection | None) -> ConnectionOut:
    mock = get_settings().mock_mode
    if conn is None:
        return ConnectionOut(connected=False, mock_mode=mock)
    return ConnectionOut(
        connected=conn.status == ConsentStatus.ACTIVE,
        status=conn.status,
        subscription_id=conn.subscription_id,
        account_count=len(conn.account_ids or []),
        mock_mode=mock,
    )
