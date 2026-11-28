"""All transactions: filter, sort, page and summarise every transaction, and change a category.

Works for both workspaces on the same data the rest of the app uses: the business's bank (live
sandbox, the demo mock or an imported statement, as GET /bank/transactions) and the personal
statement (demo or imported, as GET /personal/transactions). See docs/transactions-api.md.

Category changes are stored in `transaction_category` and audited (actor "user"). They change
only this list, its summary and the CSV export: the forecast and the budgets keep Pyxis's own
sorting, so the demo story never moves.
"""

from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.categorise import listing
from app.config import get_settings
from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client
from app.models import TransactionCategory
from app.personal import engine as personal_engine
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/transactions", tags=["transactions"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
WorkspaceQ = Annotated[Literal["business", "personal"], Query()]

DEFAULT_DAYS = 365  # how far back the list goes when no "from" date is given
MAX_DAYS = 730


class Page(BaseModel):
    items: list[dict]
    page: int
    page_size: int
    total: int
    page_count: int
    summary: dict
    types: list[dict]
    categories: list[dict]
    accounts: list[dict]
    date_from: str
    date_to: str


class CategoryIn(BaseModel):
    workspace: Literal["business", "personal"] = "business"
    category: str = Field(min_length=1, max_length=32)
    # "Always for <counterparty>": also sort every other transaction with them this way.
    always: bool = False


class ChangeOut(BaseModel):
    item: dict
    # What it was before, so the app can offer "Undo" (PUT it back, or DELETE when changed=None).
    previous: dict


# ---- Data -------------------------------------------------------------------------------
async def _rows(
    db: Session, bank: BankClient, workspace: str, start: date, end: date
) -> tuple[list[dict], list[dict]]:
    """(rows with the owner's changes applied, accounts) for a date window."""
    if workspace == "business":
        conn = active_connection(db, "business")
        try:
            accounts = await bank.list_accounts(conn.subscription_id)
            txs = []
            for a in accounts:
                txs += await bank.list_transactions(conn.subscription_id, a.account_id, start, end)
        except BankApiError as e:
            raise _bank_error(e) from e
        names = {a.account_id: a.name for a in accounts}
        rows = listing.business_rows(txs, names)
        accts = [{"id": a.account_id, "name": a.name} for a in accounts]
    else:
        from app.routers.personal import _load, _sc  # the same data as /personal/transactions

        _, state = _load(db)
        db.commit()
        rows = [
            r
            for r in listing.personal_rows(personal_engine.transactions(_sc(), state))
            if start.isoformat() <= r["date"] <= end.isoformat()
        ]
        accts = []
    by_tx, by_cp = _changes(db, workspace)
    return listing.apply_changes(workspace, rows, by_tx, by_cp), accts


def _changes(db: Session, workspace: str) -> tuple[dict[str, str], dict[str, str]]:
    by_tx: dict[str, str] = {}
    by_cp: dict[str, str] = {}
    for c in db.scalars(
        select(TransactionCategory).where(TransactionCategory.workspace == workspace)
    ):
        (by_tx if c.scope == "transaction" else by_cp)[c.key] = c.category
    return by_tx, by_cp


def _today(workspace: str) -> date:
    return get_settings().today(workspace)


def _window(workspace: str, date_from: date | None, date_to: date | None) -> tuple[date, date]:
    end = min(date_to or _today(workspace), _today(workspace))
    start = date_from or end - timedelta(days=DEFAULT_DAYS)
    if start > end:
        raise HTTPException(status_code=422, detail="'from' is after 'to'")
    return max(start, end - timedelta(days=MAX_DAYS)), end


def _filters(
    workspace: str,
    type: str | None,
    category: str | None,
    account: str | None,
    date_from: date | None,
    date_to: date | None,
    q: str | None,
    min_cents: int | None,
    max_cents: int | None,
    direction: str | None,
    changed: bool | None,
) -> listing.Filters:
    types = {t["key"] for t in listing.catalogue(workspace)["types"]}
    if type and type not in types:
        raise HTTPException(status_code=422, detail="Unknown type")
    if category and category not in listing.CATEGORIES[workspace]:
        raise HTTPException(status_code=422, detail="Unknown category")
    return listing.Filters(
        type=type,
        category=category,
        account=account,
        date_from=date_from,
        date_to=date_to,
        q=q,
        min_cents=min_cents,
        max_cents=max_cents,
        direction=direction,
        changed=changed,
    )


async def _query(
    db: Session,
    bank: BankClient,
    workspace: str,
    type: str | None,
    category: str | None,
    account: str | None,
    date_from: date | None,
    date_to: date | None,
    q: str | None,
    min_cents: int | None,
    max_cents: int | None,
    direction: str | None,
    changed: bool | None,
    sort: str,
    order: str,
):
    f = _filters(
        workspace,
        type,
        category,
        account,
        date_from,
        date_to,
        q,
        min_cents,
        max_cents,
        direction,
        changed,
    )
    start, end = _window(workspace, date_from, date_to)
    rows, accounts = await _rows(db, bank, workspace, start, end)
    hits = listing.sort_rows(workspace, listing.filtered(rows, f), sort, order)
    return f, rows, hits, accounts, start, end


# The query parameters, typed once (FastAPI reads them from each endpoint's signature).
TypeQ = Annotated[str | None, Query(max_length=32)]
CategoryQ = Annotated[str | None, Query(max_length=32)]
AccountQ = Annotated[str | None, Query(max_length=64)]
FromQ = Annotated[date | None, Query(alias="from")]
ToQ = Annotated[date | None, Query(alias="to")]
SearchQ = Annotated[str | None, Query(max_length=100)]
CentsQ = Annotated[int | None, Query(ge=0, le=10**12)]
DirectionQ = Annotated[Literal["in", "out"] | None, Query()]
ChangedQ = Annotated[bool | None, Query()]
SortQ = Annotated[Literal["date", "amount", "category", "counterparty"], Query()]
OrderQ = Annotated[Literal["asc", "desc"], Query()]


# ---- Read -------------------------------------------------------------------------------
@router.get("", response_model=Page)
async def list_transactions(
    db: DbDep,
    bank: BankDep,
    workspace: WorkspaceQ = "business",
    type: TypeQ = None,
    category: CategoryQ = None,
    account: AccountQ = None,
    date_from: FromQ = None,
    date_to: ToQ = None,
    q: SearchQ = None,
    min_cents: CentsQ = None,
    max_cents: CentsQ = None,
    direction: DirectionQ = None,
    changed: ChangedQ = None,
    sort: SortQ = "date",
    order: OrderQ = "desc",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page:
    f, rows, hits, accounts, start, end = await _query(
        db, bank, workspace, type, category, account, date_from, date_to, q,
        min_cents, max_cents, direction, changed, sort, order,
    )  # fmt: skip
    page_count = max(1, -(-len(hits) // page_size))
    offset = (page - 1) * page_size
    cat = listing.catalogue(workspace)
    return Page(
        items=[listing.public(workspace, r) for r in hits[offset : offset + page_size]],
        page=page,
        page_size=page_size,
        total=len(hits),
        page_count=page_count,
        summary=listing.summary(workspace, hits, f, rows),
        types=cat["types"],
        categories=cat["categories"],
        accounts=accounts,
        date_from=start.isoformat(),
        date_to=end.isoformat(),
    )


@router.get("/export.csv")
async def export_csv(
    db: DbDep,
    bank: BankDep,
    workspace: WorkspaceQ = "business",
    type: TypeQ = None,
    category: CategoryQ = None,
    account: AccountQ = None,
    date_from: FromQ = None,
    date_to: ToQ = None,
    q: SearchQ = None,
    min_cents: CentsQ = None,
    max_cents: CentsQ = None,
    direction: DirectionQ = None,
    changed: ChangedQ = None,
    sort: SortQ = "date",
    order: OrderQ = "desc",
) -> Response:
    """The filtered set as a spreadsheet (UTF-8 with BOM so Excel shows Greek correctly)."""
    _, _, hits, _, _, _ = await _query(
        db, bank, workspace, type, category, account, date_from, date_to, q,
        min_cents, max_cents, direction, changed, sort, order,
    )  # fmt: skip
    out = io.StringIO()
    out.write("﻿")
    w = csv.writer(out)
    w.writerow(["date", "counterparty", "description", "amount_eur", "category", "type", "changed"])
    labels = listing.CATEGORIES[workspace]
    for r in hits:
        w.writerow(
            [
                r["date"],
                _safe(r["counterparty"]),
                _safe(r["description"]),
                f"{r['amount_cents'] / 100:.2f}",
                labels[r["category"]][0],
                r["type"],
                "yes" if r["changed"] else "",
            ]
        )
    return Response(
        out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="pyxis-{workspace}-transactions.csv"'
        },
    )


# A cell a spreadsheet may run as a formula (OWASP "CSV injection"): =, +, -, @, a tab or a carriage
# return first, also after leading spaces, and the full-width forms some spreadsheets accept.
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r", "\n", "\uff1d", "\uff0b", "\uff0d", "\uff20")


def _safe(text: str) -> str:
    """No spreadsheet formulas from bank or statement text: such a cell starts with a quote."""
    return f"'{text}" if text.lstrip(" ")[:1] in _FORMULA_START else text


@router.get("/rules")
def rules(db: DbDep, workspace: WorkspaceQ = "business") -> list[dict]:
    """Every "always for <counterparty>" rule the owner made."""
    labels = listing.CATEGORIES[workspace]
    out = []
    for c in db.scalars(
        select(TransactionCategory)
        .where(
            TransactionCategory.workspace == workspace, TransactionCategory.scope == "counterparty"
        )
        .order_by(TransactionCategory.id)
    ):
        if c.category not in labels:
            continue
        out.append(
            {
                "id": c.id,
                "counterparty": c.label,
                "category": c.category,
                "category_label": labels[c.category][0],
                "category_label_el": labels[c.category][1],
                "updated_at": c.updated_at.isoformat(),
            }
        )
    return out


# ---- Change -----------------------------------------------------------------------------
async def _find(db: Session, bank: BankClient, workspace: str, tx_id: str) -> dict:
    end = _today(workspace)
    rows, _ = await _rows(db, bank, workspace, end - timedelta(days=MAX_DAYS), end)
    row = next((r for r in rows if r["id"] == tx_id), None)
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return row


def _get(db: Session, workspace: str, scope: str, key: str) -> TransactionCategory | None:
    return db.scalars(
        select(TransactionCategory).where(
            TransactionCategory.workspace == workspace,
            TransactionCategory.scope == scope,
            TransactionCategory.key == key,
        )
    ).first()


def _set(db: Session, workspace: str, scope: str, key: str, category: str, label: str) -> None:
    row = _get(db, workspace, scope, key)
    if row is None:
        db.add(
            TransactionCategory(
                workspace=workspace, scope=scope, key=key, category=category, label=label[:200]
            )
        )
    else:
        row.category, row.label = category, label[:200]


def _drop(db: Session, workspace: str, scope: str, key: str) -> bool:
    row = _get(db, workspace, scope, key)
    if row is not None:
        db.delete(row)
    return row is not None


@router.put("/{tx_id}/category", response_model=ChangeOut)
async def change_category(tx_id: str, body: CategoryIn, db: DbDep, bank: BankDep) -> ChangeOut:
    ws = body.workspace
    labels = listing.CATEGORIES[ws]
    if body.category not in labels:
        raise HTTPException(status_code=422, detail="Unknown category")
    row = await _find(db, bank, ws, tx_id)
    previous = {"category": row["category"], "changed": row["changed"]}
    who = row["counterparty"]
    if body.always:
        # The rule decides this one too: drop a one-off choice that would hide it.
        _drop(db, ws, "transaction", tx_id)
        _set(db, ws, "counterparty", row["counterparty_key"], body.category, who)
    elif body.category == row["auto_category"] and row["changed"] != "counterparty":
        _drop(db, ws, "transaction", tx_id)  # back to what Pyxis chose: nothing to remember
    else:
        _set(db, ws, "transaction", tx_id, body.category, row["description"])
    new_en, new_el = labels[body.category][:2]
    old_en, old_el = labels[row["category"]][:2]
    audit.record(
        db,
        actor="user",
        action="transactions.rule.saved" if body.always else "transactions.category.changed",
        entity_type="transaction",
        entity_id=tx_id[:128],
        summary=(
            f"Always sort {who} as {new_en}"
            if body.always
            else f"Moved {who} ({row['date']}) from {old_en} to {new_en}"
        ),
        summary_el=(
            f"Πάντα «{new_el}» για {who}"
            if body.always
            else f"{who} ({row['date']}): από «{old_el}» σε «{new_el}»"
        ),
        details={
            "workspace": ws,
            "transaction_id": tx_id,
            "counterparty": who,
            "from": row["category"],
            "to": body.category,
            "always": body.always,
        },
    )
    db.commit()
    return ChangeOut(item=listing.public(ws, await _find(db, bank, ws, tx_id)), previous=previous)


@router.delete("/{tx_id}/category", response_model=ChangeOut)
async def reset_category(
    tx_id: str,
    db: DbDep,
    bank: BankDep,
    workspace: WorkspaceQ = "business",
    rule: bool = True,
) -> ChangeOut:
    """Back to Pyxis's own category: drops the one-off choice and (unless rule=false) the
    "always for <counterparty>" rule that sorted it."""
    row = await _find(db, bank, workspace, tx_id)
    previous = {"category": row["category"], "changed": row["changed"]}
    dropped = _drop(db, workspace, "transaction", tx_id)
    if rule and row["changed"] == "counterparty":
        dropped = _drop(db, workspace, "counterparty", row["counterparty_key"]) or dropped
    if dropped:
        en, el = listing.CATEGORIES[workspace][row["auto_category"]][:2]
        audit.record(
            db,
            actor="user",
            action="transactions.category.reset",
            entity_type="transaction",
            entity_id=tx_id[:128],
            summary=f"{row['counterparty']} back to Pyxis's choice: {en}",
            summary_el=f"{row['counterparty']}: πίσω στην επιλογή της Pyxis, «{el}»",
            details={
                "workspace": workspace,
                "transaction_id": tx_id,
                "from": row["category"],
                "to": row["auto_category"],
                "rule_removed": rule and row["changed"] == "counterparty",
            },
        )
        db.commit()
    return ChangeOut(
        item=listing.public(workspace, await _find(db, bank, workspace, tx_id)), previous=previous
    )


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, db: DbDep) -> dict:
    c = db.get(TransactionCategory, rule_id)
    if c is None or c.scope != "counterparty":
        raise HTTPException(status_code=404, detail="Rule not found")
    db.delete(c)
    audit.record(
        db,
        actor="user",
        action="transactions.rule.removed",
        entity_type="transaction_rule",
        entity_id=str(rule_id),
        summary=f"Stopped always sorting {c.label}",
        summary_el=f"Τέλος ο κανόνας για {c.label}",
        details={"workspace": c.workspace, "counterparty": c.label, "category": c.category},
    )
    db.commit()
    return {"status": "removed"}
