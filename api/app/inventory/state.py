"""The single `inventory_state` row: {"assets": [...], "stock": [...], "actions": {need_id: {...}}}.

No row means the demo bakery's seeded inventory (app/inventory/seed.py). The row is written on the
first change (an edit, or a decision on a need), with the whole lists, so later seeds never
overwrite what the owner entered.
"""

from __future__ import annotations

import copy
from datetime import date
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.inventory import seed
from app.models import InventoryState

ROW = 1


def default(today: date) -> dict[str, Any]:
    return {"assets": seed.assets(today), "stock": seed.stock(), "actions": {}}


def read(db: Session, today: date) -> dict[str, Any]:
    row = db.get(InventoryState, ROW)
    base = default(today)
    if row and row.data:
        data = copy.deepcopy(row.data)
        for key in ("assets", "stock", "actions"):
            if key in data:
                base[key] = data[key]
    return base


def save(db: Session, data: dict[str, Any]) -> None:
    """Stage the new state; the caller commits (with its audit entry)."""
    row = db.get(InventoryState, ROW)
    if row is None:
        try:
            with db.begin_nested():
                db.add(InventoryState(id=ROW, data=data))
            return
        except IntegrityError:
            row = db.get(InventoryState, ROW, populate_existing=True)
            assert row is not None
    row.data = data
    flag_modified(row, "data")
