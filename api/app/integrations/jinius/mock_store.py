"""Where the mock Jinius gateway keeps its state: row 1 of `jinius_state`, one JSON document.

The mock stands in for a remote system, so it uses its own short database session (like a remote
call would), not the request's. `MemoryStore` is for unit tests that need no database.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any, Protocol, TypeVar

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

T = TypeVar("T")
GATEWAY_ROW = 1


def empty_state() -> dict[str, Any]:
    return {
        "counters": {},
        "invitations": {},
        "tenders": {},
        "shop": None,
        "remittances": {},
        "paid_marks": {},
    }


class Store(Protocol):
    def read(self) -> dict[str, Any]: ...

    def mutate(self, fn: Callable[[dict[str, Any]], T]) -> T:
        """Run `fn` on the state under a row lock and save what it changed."""
        ...


class MemoryStore:
    def __init__(self) -> None:
        self.data = empty_state()

    def read(self) -> dict[str, Any]:
        return copy.deepcopy(self.data)

    def mutate(self, fn: Callable[[dict[str, Any]], T]) -> T:
        data = copy.deepcopy(self.data)
        out = fn(data)
        self.data = data
        return out


class DbStore:
    def _session(self):
        from app.db import SessionLocal

        return SessionLocal()

    def read(self) -> dict[str, Any]:
        from app.models import JiniusState

        with self._session() as db:
            row = db.get(JiniusState, GATEWAY_ROW)
            return _normalise(row.data if row else None)

    def mutate(self, fn: Callable[[dict[str, Any]], T]) -> T:
        from app.models import JiniusState

        with self._session() as db:
            if db.get(JiniusState, GATEWAY_ROW) is None:
                try:  # two first writes can race: create inside a savepoint
                    with db.begin_nested():
                        db.add(JiniusState(id=GATEWAY_ROW, data=empty_state()))
                except IntegrityError:
                    pass
            row = db.get(JiniusState, GATEWAY_ROW, with_for_update=True, populate_existing=True)
            assert row is not None
            data = _normalise(row.data)
            out = fn(data)
            row.data = data
            flag_modified(row, "data")
            db.commit()
            return out


def _normalise(data: dict[str, Any] | None) -> dict[str, Any]:
    base = empty_state()
    if data:
        base.update(copy.deepcopy(data))
    return base
