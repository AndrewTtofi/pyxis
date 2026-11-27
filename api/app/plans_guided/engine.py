"""Guided plans, the pure part: step models, ordering and completion. No database, no I/O.

A plan is a short numbered list of steps. Each step says what to do, how (in plain words), who
does it (you / Pyxis / Bank of Cyprus / Jinius), by when, and carries at most one button. Steps
unlock in order: the first step that isn't done is "ready", the ones after it are "locked".
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Who = Literal["you", "pyxis", "boc", "jinius"]
StepStatus = Literal["locked", "ready", "done"]
WHO_WORDS: dict[str, tuple[str, str]] = {
    "you": ("You", "Εσείς"),
    "pyxis": ("Pyxis", "Η Pyxis"),
    "boc": ("Bank of Cyprus", "Τράπεζα Κύπρου"),
    "jinius": ("Jinius", "Jinius"),
}


class StepAction(BaseModel):
    """One button. Either a link (`href`) or an API call the owner confirms (`method` + `path`)."""

    label: str
    label_el: str
    href: str | None = None
    method: Literal["POST"] | None = None
    path: str | None = None
    body: dict[str, Any] | None = None


class StepSpec(BaseModel):
    """What a feature passes to `service.create_plan` for each step."""

    id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    title: str
    title_el: str
    how: str
    how_el: str
    who: Who
    due: date | None = None
    action: StepAction | None = None
    # Optional automatic completion: the name of a check registered with `service.register_check`
    # (e.g. "loan_applied"); the step is marked done as soon as the check returns True.
    done_when: str | None = None
    # Optional side effect once the step is done: the name of a hook registered with
    # `service.register_on_done` (e.g. "funding_hire" puts the new baker on the payroll staff list).
    on_done: str | None = None
    # Optional extra text the owner may need (a job ad draft to copy, a reference number).
    draft: str | None = None
    draft_el: str | None = None


class Step(StepSpec):
    n: int
    status: StepStatus = "locked"
    done_at: datetime | None = None
    done_by: str | None = None  # "user" | "auto:<check>"


def number(specs: list[StepSpec]) -> list[Step]:
    ids = [s.id for s in specs]
    if len(set(ids)) != len(ids):
        raise ValueError("Step ids must be unique")
    if not specs:
        raise ValueError("A plan needs at least one step")
    return order([Step(**s.model_dump(), n=i) for i, s in enumerate(specs, start=1)])


def order(steps: list[Step]) -> list[Step]:
    """Recompute statuses: done stays done; the first not-done step is ready; the rest locked."""
    ready_given = False
    out = []
    for s in sorted(steps, key=lambda s: s.n):
        if s.done_at is not None:
            status: StepStatus = "done"
        elif not ready_given:
            status, ready_given = "ready", True
        else:
            status = "locked"
        out.append(s.model_copy(update={"status": status}))
    return out


class StepLocked(Exception):
    pass


def complete(steps: list[Step], step_id: str, when: datetime, by: str = "user") -> list[Step]:
    """Mark a step done. Only the ready step can be completed (steps unlock in order); completing
    a done step again is a no-op."""
    steps = order(steps)
    target = next((s for s in steps if s.id == step_id), None)
    if target is None:
        raise KeyError(step_id)
    if target.status == "done":
        return steps
    if target.status != "ready":
        raise StepLocked(step_id)
    return order(
        [s.model_copy(update={"done_at": when, "done_by": by}) if s.id == step_id else s
         for s in steps]
    )  # fmt: skip


def next_step(steps: list[Step]) -> Step | None:
    return next((s for s in order(steps) if s.status == "ready"), None)


def progress(steps: list[Step]) -> tuple[int, int]:
    return sum(1 for s in steps if s.done_at is not None), len(steps)
