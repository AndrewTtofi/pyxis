"""Next best actions (`GET /actions/next`): the ranked Bank of Cyprus, Jinius and JCC steps that
help this customer right now (app/actions/engine.py). Read only: taking an action calls the
existing endpoint in its `path`, which runs the funds check and writes the audit log."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.actions import engine
from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.routers.bank import _bank_error

router = APIRouter(prefix="/actions", tags=["actions"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]


@router.get("/next", response_model=engine.NextActionsOut)
async def next_actions(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    workspace: Literal["business", "personal"] = "business",
    lang: Literal["en", "el"] = "en",
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
) -> engine.NextActionsOut:
    try:
        return await engine.next_actions(db, bank, jinius, workspace, lang, limit)
    except BankApiError as e:
        raise _bank_error(e) from e
