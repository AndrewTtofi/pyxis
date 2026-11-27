"""Data source per workspace (demo | boc | import): one JSON row. Contract: docs/own-data.md."""

from __future__ import annotations

import copy
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.config import get_settings
from app.models import BusinessProfile, DataSourceState, ImportedTransaction, PersonalState

Workspace = Literal["business", "personal"]
WORKSPACES: tuple[Workspace, ...] = ("business", "personal")
STATE_ID = 1


def default_source() -> str:
    return "demo" if get_settings().mock_mode else "boc"


def read_state(db: Session) -> dict[str, Any]:
    row = db.get(DataSourceState, STATE_ID)
    return copy.deepcopy(row.data) if row and row.data else {}


def workspace_state(db: Session, workspace: str) -> dict[str, Any]:
    ws = read_state(db).get(workspace) or {}
    return ws if ws.get("source") else {"source": default_source()}


def source_for(db: Session, workspace: str) -> str:
    return workspace_state(db, workspace)["source"]


def is_imported(db: Session, workspace: str) -> bool:
    return source_for(db, workspace) == "import"


# The source row as it was at the start of the current request (set by a middleware in main.py),
# so code without a session (Settings.today) never opens a second connection mid-request.
_request_state: ContextVar[dict[str, Any] | None] = ContextVar("data_sources", default=None)


def load_for_request() -> object:
    """Read the row once with a short session of its own; returns a token for `reset_request`."""
    from app.db import SessionLocal

    try:
        with SessionLocal() as db:
            state = read_state(db)
    except Exception:
        state = {}
    return _request_state.set(state)


def reset_request(token: object) -> None:
    _request_state.reset(token)  # type: ignore[arg-type]


def current_source(workspace: str) -> str:
    """The workspace's source without a session: the request's snapshot, else a fresh read."""
    state = _request_state.get()
    if state is None:
        from app.db import SessionLocal

        try:
            with SessionLocal() as db:
                state = read_state(db)
        except Exception:
            state = {}
    ws = state.get(workspace) or {}
    return ws.get("source") or default_source()


def is_demo_now(workspace: str) -> bool:
    """True while the workspace shows the demo scenario: the offline demo, or the live BoC
    sandbox with the demo story layered on top (BOC_STORY=overlay)."""
    source = current_source(workspace)
    return source == "demo" or (source == "boc" and get_settings().story_overlay)


def _row(db: Session) -> DataSourceState:
    row = db.get(DataSourceState, STATE_ID)
    if row is None:
        try:
            with db.begin_nested():
                db.add(DataSourceState(id=STATE_ID, data={}))
        except IntegrityError:
            pass
        row = db.get(DataSourceState, STATE_ID, populate_existing=True)
        assert row is not None
    return row


def write_workspace(db: Session, workspace: str, ws: dict[str, Any] | None) -> None:
    """Replace one workspace's entry (None = back to the default source)."""
    row = _row(db)
    data = copy.deepcopy(row.data or {})
    if ws is None:
        data.pop(workspace, None)
    else:
        data[workspace] = ws | {"version": uuid.uuid4().hex[:12]}
    row.data = data
    flag_modified(row, "data")
    if _request_state.get() is not None:
        _request_state.set(copy.deepcopy(data))


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def sync_account_type(db: Session) -> None:
    """What the owner manages follows the imports, so demo data never shows on a real user's
    other side: the imported workspaces, or "both" (the demo default) when nothing is imported."""
    imported = [w for w in WORKSPACES if is_imported(db, w)]
    value = imported[0] if len(imported) == 1 else "both"
    profile = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    if profile is None:
        if value == "both":
            return
        # A blank profile, so the demo bakery's name never shows for a real user.
        profile = BusinessProfile(name="", owner_name="", sector="other", city="", vat_number="")
        db.add(profile)
    elif not imported and not profile.name:
        db.delete(profile)  # the blank profile made for an import: back to the demo defaults
        return
    profile.account_type = value


def clear_personal_state(db: Session) -> None:
    db.execute(delete(PersonalState))


def clear_imports(db: Session) -> None:
    """Used by the demo reset: no imported data, no source row."""
    db.execute(delete(ImportedTransaction))
    db.execute(delete(DataSourceState))
    if _request_state.get() is not None:
        _request_state.set({})
