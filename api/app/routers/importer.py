"""Statement import (`/import`): upload a Bank of Cyprus 1bank export, preview, commit, delete.

The instant fallback until the BoC Open Banking (PSD2) connection is live. Contract:
docs/own-data.md.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.importer import service
from app.importer.statement import FIELDS, MAX_BYTES, StatementError, parse
from app.integrations import factory

router = APIRouter(prefix="/import", tags=["import"])

DbDep = Annotated[Session, Depends(get_db)]
WorkspaceT = Literal["business", "personal"]


def _err(e: StatementError) -> HTTPException:
    return HTTPException(status_code=e.status, detail={"en": e.en, "el": e.el})


async def _read(file: UploadFile) -> bytes:
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "en": "The file is larger than 5 MB.",
                "el": "Το αρχείο είναι μεγαλύτερο από 5 MB.",
            },
        )
    return data


def _mapping(raw: str | None) -> dict[str, str | None] | None:
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail="mapping must be a JSON object") from e
    if not isinstance(value, dict):
        raise HTTPException(status_code=422, detail="mapping must be a JSON object")
    out: dict[str, str | None] = {}
    for k, v in value.items():
        if k in FIELDS and (v is None or (isinstance(v, str) and len(v) <= 200)):
            out[k] = v
    return out


def _parse(
    file: UploadFile, data: bytes, mapping: str | None, date_format: str | None, decimal: str | None
):
    try:
        return parse(file.filename or "", data, _mapping(mapping), date_format, decimal)
    except StatementError as e:
        raise _err(e) from e


@router.post("/preview")
async def preview(
    file: Annotated[UploadFile, File()],
    workspace: Annotated[WorkspaceT, Form()],
    mapping: Annotated[str | None, Form(max_length=4000)] = None,
    date_format: Annotated[str | None, Form(max_length=16)] = None,
    decimal: Annotated[str | None, Form(max_length=8)] = None,
) -> dict[str, Any]:
    data = await _read(file)
    parsed = _parse(file, data, mapping, date_format, decimal)
    return service.preview(workspace, file.filename or "statement", parsed)


@router.post("/commit")
async def commit(
    db: DbDep,
    file: Annotated[UploadFile, File()],
    workspace: Annotated[WorkspaceT, Form()],
    mapping: Annotated[str | None, Form(max_length=4000)] = None,
    date_format: Annotated[str | None, Form(max_length=16)] = None,
    decimal: Annotated[str | None, Form(max_length=8)] = None,
    account_name: Annotated[str | None, Form(max_length=60)] = None,
    account_kind: Annotated[Literal["current", "savings", "card"] | None, Form()] = None,
    balance_cents: Annotated[int | None, Form(ge=-100_000_000_000, le=100_000_000_000)] = None,
) -> dict[str, Any]:
    data = await _read(file)
    parsed = _parse(file, data, mapping, date_format, decimal)
    out = service.commit(
        db, workspace, file.filename or "statement", parsed, account_name, account_kind,
        balance_cents,
    )  # fmt: skip
    _drop_cached_clients()
    return out


@router.delete("")
def delete_import(db: DbDep, workspace: Annotated[WorkspaceT, Query()]) -> dict[str, Any]:
    service.remove(db, workspace)
    _drop_cached_clients()
    return status(db)


@router.get("/status")
def status(db: DbDep) -> dict[str, Any]:
    return service.status(db) | {"mock_mode": get_settings().mock_mode}


def _drop_cached_clients() -> None:
    """The demo mocks were built for the pinned date; rebuild them after a source change."""
    factory.get_bank_client.cache_clear()  # type: ignore[attr-defined]
    factory.get_jinius_client.cache_clear()  # type: ignore[attr-defined]
