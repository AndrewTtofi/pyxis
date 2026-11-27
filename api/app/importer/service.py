"""Preview, commit and delete an uploaded Bank of Cyprus statement. Contract: docs/own-data.md."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import audit, sources
from app.categorise import categorise
from app.importer.statement import PRESET, Parsed, Row
from app.models import ImportedTransaction

PREVIEW_ROWS = 20
KINDS = ("current", "savings", "card")
KIND_NAME = {
    "current": ("Current account", "Τρεχούμενος λογαριασμός"),
    "savings": ("Savings account", "Αποταμιευτικός λογαριασμός"),
    "card": ("Credit card", "Πιστωτική κάρτα"),
}


def chronological(rows: list[Row]) -> list[Row]:
    """Oldest first. 1bank lists newest first; keep same-day order as the file meant it."""
    if len(rows) > 1 and rows[0].date > rows[-1].date:
        rows = list(reversed(rows))
    return sorted(rows, key=lambda r: r.date)  # stable: same-day order kept


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


def account_info(
    parsed: Parsed,
    rows: list[Row],
    account_name: str | None = None,
    account_kind: str | None = None,
    balance_cents: int | None = None,
) -> dict[str, Any]:
    kind = account_kind if account_kind in KINDS else (parsed.account_kind or "current")
    name_en, name_el = KIND_NAME[kind]
    name = (account_name or "").strip()[:60]
    acc_id = _slug(name) if name else (parsed.account_id or kind)
    digits = re.sub(r"\D", "", parsed.account_id or "")
    if balance_cents is not None:
        bal, source = balance_cents, "user"
    elif rows and rows[-1].balance_cents is not None:
        bal, source = rows[-1].balance_cents, "file"
    elif parsed.ledger_balance_cents is not None:
        bal, source = parsed.ledger_balance_cents, "file"
    else:
        bal, source = sum(r.amount_cents for r in rows), "sum"
    return {
        "id": acc_id or kind,
        "name": name or name_en,
        "name_el": name or name_el,
        "kind": kind,
        "currency": "EUR",
        "iban_masked": f"•••• {digits[-4:]}" if len(digits) >= 4 else "",
        "balance_cents": int(bal),
        "balance_from": source,
    }


def _category(workspace: str, r: Row) -> tuple[str, str]:
    c = categorise(r.description, r.amount_cents, r.counterparty)
    return (c.business if workspace == "business" else c.personal), c.merchant


def preview(workspace: str, file_name: str, parsed: Parsed) -> dict[str, Any]:
    rows = chronological(parsed.rows)
    info = account_info(parsed, rows)
    sample = []
    for r in parsed.rows[:PREVIEW_ROWS]:  # file order, as the user sees the file
        cat, merchant = _category(workspace, r)
        sample.append(
            {
                "date": r.date.isoformat(),
                "description": r.description,
                "counterparty": merchant,
                "amount_cents": r.amount_cents,
                "balance_cents": r.balance_cents,
                "category": cat,
            }
        )
    return {
        "workspace": workspace,
        "file_name": file_name,
        "format": parsed.format,
        "preset": PRESET,
        "looks_like_boc": parsed.looks_like_boc,
        "encoding": parsed.encoding,
        "delimiter": parsed.delimiter,
        "headers": parsed.headers,
        "mapping": parsed.mapping,
        "date_format": parsed.date_format,
        "decimal": parsed.decimal,
        "account": {k: info[k] for k in ("id", "name", "name_el", "kind", "currency")}
        | {"balance_cents": info["balance_cents"], "balance_from": info["balance_from"]},
        "row_count": len(parsed.rows),
        "skipped": parsed.skipped,
        "date_from": rows[0].date.isoformat(),
        "date_to": rows[-1].date.isoformat(),
        "rows": sample,
        "warnings": [{"code": w.code, "en": w.en, "el": w.el} for w in parsed.warnings],
    }


def commit(
    db: Session,
    workspace: str,
    file_name: str,
    parsed: Parsed,
    account_name: str | None = None,
    account_kind: str | None = None,
    balance_cents: int | None = None,
) -> dict[str, Any]:
    rows = chronological(parsed.rows)
    info = account_info(parsed, rows, account_name, account_kind, balance_cents)
    acc_id = info["id"]
    was_imported = sources.is_imported(db, workspace)
    # Replace this account's earlier rows: re-uploading a newer export never duplicates.
    db.execute(
        delete(ImportedTransaction).where(
            ImportedTransaction.workspace == workspace, ImportedTransaction.account == acc_id
        )
    )
    for seq, r in enumerate(rows):
        cat, merchant = _category(workspace, r)
        db.add(
            ImportedTransaction(
                workspace=workspace,
                account=acc_id,
                seq=seq,
                on_date=r.date,
                amount_cents=r.amount_cents,
                balance_cents=r.balance_cents,
                currency=r.currency or "EUR",
                description=r.description,
                counterparty=merchant[:200],
                category=cat,
            )
        )
    ws = sources.workspace_state(db, workspace) if was_imported else {}
    accounts = dict(ws.get("accounts") or {})
    accounts[acc_id] = {k: v for k, v in info.items() if k != "id"} | {
        "date_from": rows[0].date.isoformat(),
        "date_to": rows[-1].date.isoformat(),
        "rows": len(rows),
    }
    files = [f for f in ws.get("files") or [] if f.get("account") != acc_id]
    files.append(
        {
            "name": file_name[:120],
            "format": parsed.format,
            "preset": PRESET,
            "rows": len(rows),
            "account": acc_id,
        }
    )
    sources.write_workspace(
        db,
        workspace,
        {
            "source": "import",
            "imported_at": sources.now_iso(),
            "accounts": accounts,
            "files": files,
        },
    )
    if workspace == "personal" and not was_imported:
        sources.clear_personal_state(db)  # demo decisions and goals don't belong to real data
    db.flush()
    sources.sync_account_type(db)
    side_en, side_el = (
        ("business", "επιχειρηματικό") if workspace == "business" else ("personal", "προσωπικό")
    )
    audit.record(
        db,
        actor="user",
        action="import.committed",
        entity_type="import",
        entity_id=f"{workspace}:{acc_id}",
        summary=f"Imported {len(rows)} transactions from a Bank of Cyprus statement "
        f"({file_name[:60]}) into the {side_en} side",
        summary_el=f"Εισαγωγή {len(rows)} συναλλαγών από κίνηση λογαριασμού της Τράπεζας Κύπρου "
        f"({file_name[:60]}) στο {side_el} μέρος",
        details={
            "workspace": workspace,
            "account": acc_id,
            "rows": len(rows),
            "format": parsed.format,
            "date_from": rows[0].date.isoformat(),
            "date_to": rows[-1].date.isoformat(),
            "balance_from": info["balance_from"],
        },
    )
    db.commit()
    return {
        "workspace": workspace,
        "source": "import",
        "rows": len(rows),
        "accounts": list(accounts),
        "date_from": rows[0].date.isoformat(),
        "date_to": rows[-1].date.isoformat(),
    }


def remove(db: Session, workspace: str) -> None:
    was_imported = sources.is_imported(db, workspace)
    n = db.scalar(
        select(func.count())
        .select_from(ImportedTransaction)
        .where(ImportedTransaction.workspace == workspace)
    )
    db.execute(delete(ImportedTransaction).where(ImportedTransaction.workspace == workspace))
    sources.write_workspace(db, workspace, None)
    if workspace == "personal" and was_imported:
        sources.clear_personal_state(db)
    db.flush()
    sources.sync_account_type(db)
    if was_imported or n:
        audit.record(
            db,
            actor="user",
            action="import.deleted",
            entity_type="import",
            entity_id=workspace,
            summary=f"Deleted {n} imported transactions; back to "
            f"{'demo data' if sources.default_source() == 'demo' else 'the bank connection'}",
            summary_el=f"Διαγραφή {n} εισαγόμενων συναλλαγών· επιστροφή στα "
            f"{'δεδομένα επίδειξης' if sources.default_source() == 'demo' else 'δεδομένα της τράπεζας'}",
            details={"workspace": workspace, "rows": n},
        )
    db.commit()


def status(db: Session) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for w in sources.WORKSPACES:
        ws = sources.workspace_state(db, w)
        accounts = ws.get("accounts") or {}
        out[w] = {
            "source": ws["source"],
            "imported_at": ws.get("imported_at"),
            "rows": sum(int(a.get("rows", 0)) for a in accounts.values()),
            "accounts": [
                {
                    "id": k,
                    "name": a.get("name"),
                    "name_el": a.get("name_el"),
                    "kind": a.get("kind"),
                    "balance_cents": a.get("balance_cents"),
                    "date_from": a.get("date_from"),
                    "date_to": a.get("date_to"),
                }
                for k, a in accounts.items()
            ],
            "date_from": min((a.get("date_from") for a in accounts.values()), default=None),
            "date_to": max((a.get("date_to") for a in accounts.values()), default=None),
        }
    return out
