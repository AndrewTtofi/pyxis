"""Guided plans (app/plans_guided): list, the next step, complete a step, stop a plan.

Plans are created by the features that recommend something (e.g. `POST /funding/accept`); the
owner ticks steps off here. Every write is audited.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.plans_guided import service
from app.plans_guided.service import PlanError

router = APIRouter(prefix="/plans", tags=["plans"])
DbDep = Annotated[Session, Depends(get_db)]
Workspace = Literal["business", "personal"]


def _err(db: Session, e: PlanError) -> JSONResponse:
    db.rollback()
    return JSONResponse({"detail": e.en, "detail_el": e.el}, status_code=e.status)


@router.get("")
def list_plans(db: DbDep, workspace: Annotated[Workspace | None, Query()] = None) -> dict:
    rows = service.list_rows(db, workspace)
    db.commit()  # automatic checks may have ticked steps off
    return {"plans": [service.plan_out(r) for r in rows]}


@router.get("/next")
def next_step(db: DbDep, workspace: Annotated[Workspace, Query()] = "business") -> dict:
    out = service.next_out(db, workspace)
    db.commit()
    return {"next": out}


@router.get("/{plan_id}")
def get_plan(plan_id: int, db: DbDep):
    try:
        row = service.get(db, plan_id)
    except PlanError as e:
        return _err(db, e)
    service.sync(db, row)
    db.commit()
    return service.plan_out(row)


@router.post("/{plan_id}/steps/{step_id}/complete")
def complete(plan_id: int, step_id: str, db: DbDep):
    try:
        row = service.complete_step(db, service.get(db, plan_id), step_id)
    except PlanError as e:
        return _err(db, e)
    service.sync(db, row)
    db.commit()
    return service.plan_out(row)


@router.post("/{plan_id}/cancel")
def cancel(plan_id: int, db: DbDep):
    try:
        row = service.cancel(db, service.get(db, plan_id))
    except PlanError as e:
        return _err(db, e)
    db.commit()
    return service.plan_out(row)
