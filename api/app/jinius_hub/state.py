"""Pyxis's own Jinius decisions: `jinius_state` row 2 (row 1 belongs to the mock gateway).

{"dismissed": [supplier_id, ...],
 "tenders": {tender_id: {"saving_id", "current", "units_per_year", "label", "label_el"}}}
"""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import JiniusState

LOCAL_ROW = 2


def default() -> dict[str, Any]:
    return {"dismissed": [], "tenders": {}}


def _normalise(data: dict[str, Any] | None) -> dict[str, Any]:
    base = default()
    if data:
        base.update(copy.deepcopy(data))
    return base


def read(db: Session) -> dict[str, Any]:
    row = db.get(JiniusState, LOCAL_ROW)
    return _normalise(row.data if row else None)


def save(db: Session, data: dict[str, Any]) -> None:
    """Stage the new state; the caller commits (with its audit entry)."""
    row = db.get(JiniusState, LOCAL_ROW)
    if row is None:
        try:
            with db.begin_nested():
                db.add(JiniusState(id=LOCAL_ROW, data=data))
            return
        except IntegrityError:
            row = db.get(JiniusState, LOCAL_ROW, populate_existing=True)
            assert row is not None
    row.data = data
    flag_modified(row, "data")
