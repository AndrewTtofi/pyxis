"""Guided plans, the database part (docs/guided-plans.md).

Any feature can create a plan:

    from app.plans_guided import service as guided
    from app.plans_guided.engine import StepSpec, StepAction
    plan = guided.create_plan(db, kind="funding.finance_and_hire", workspace="business",
                              title=..., title_el=..., summary=..., summary_el=...,
                              steps=[StepSpec(...), ...], source="funding",
                              dedupe_key="funding:oven:2026-12", context={...})

Creating, completing a step and cancelling are audited; the caller commits. Automatic steps use a
check registered with `register_check(name, fn)`, where `fn(db, plan_row) -> bool` (read only).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.models import GuidedPlan
from app.plans_guided import engine as E

Check = Callable[[Session, GuidedPlan], bool]
_CHECKS: dict[str, Check] = {}
OnDone = Callable[[Session, GuidedPlan, E.Step], None]
_ON_DONE: dict[str, OnDone] = {}


class PlanError(Exception):
    def __init__(self, status: int, en: str, el: str) -> None:
        super().__init__(en)
        self.status, self.en, self.el = status, en, el


def register_check(name: str, fn: Check) -> None:
    _CHECKS[name] = fn


def register_on_done(name: str, fn: OnDone) -> None:
    """A side effect when a step with `on_done=name` is completed (it audits its own writes)."""
    _ON_DONE[name] = fn


def _after(db: Session, row: GuidedPlan, step: E.Step) -> None:
    hook = _ON_DONE.get(step.on_done or "")
    if hook is not None:
        hook(db, row, step)


def _now() -> datetime:
    return datetime.now(UTC)


def steps_of(row: GuidedPlan) -> list[E.Step]:
    return E.order([E.Step.model_validate(s) for s in (row.data or {}).get("steps", [])])


def _save_steps(row: GuidedPlan, steps: list[E.Step]) -> None:
    row.data = {**(row.data or {}), "steps": [s.model_dump(mode="json") for s in steps]}
    done, total = E.progress(steps)
    if done == total and row.status == "active":
        row.status = "done"


def create_plan(
    db: Session,
    *,
    kind: str,
    workspace: str,
    title: str,
    title_el: str,
    steps: list[E.StepSpec],
    source: str,
    dedupe_key: str,
    summary: str = "",
    summary_el: str = "",
    context: dict[str, Any] | None = None,
    actor: str = "user",
) -> GuidedPlan:
    """A new active plan; an active plan with the same dedupe key is returned as it is."""
    prev = db.scalars(
        select(GuidedPlan).where(GuidedPlan.dedupe_key == dedupe_key, GuidedPlan.status == "active")
    ).first()
    if prev is not None:
        return prev
    numbered = E.number(steps)
    row = GuidedPlan(
        kind=kind,
        workspace=workspace,
        status="active",
        dedupe_key=dedupe_key,
        data={
            "title": title,
            "title_el": title_el,
            "summary": summary,
            "summary_el": summary_el,
            "source": source,
            "context": context or {},
            "steps": [s.model_dump(mode="json") for s in numbered],
        },
    )
    db.add(row)
    db.flush()
    audit.record(
        db,
        actor=actor,
        action="guided_plan.created",
        entity_type="guided_plan",
        entity_id=str(row.id),
        summary=f"Plan created: {title} ({len(numbered)} steps)",
        summary_el=f"Δημιουργήθηκε πλάνο: {title_el} ({len(numbered)} βήματα)",
        details={"kind": kind, "source": source, "steps": [s.id for s in numbered]},
    )
    return row


def sync(db: Session, row: GuidedPlan) -> bool:
    """Run the automatic checks of the ready step (and the ones after it, in order). True if
    anything changed (the caller commits)."""
    if row.status != "active":
        return False
    steps = steps_of(row)
    changed = False
    while True:
        nxt = E.next_step(steps)
        check = _CHECKS.get(nxt.done_when or "") if nxt else None
        if nxt is None or check is None:
            break
        try:
            ok = check(db, row)
        except Exception:  # noqa: BLE001 - a failing check just leaves the step to the owner
            ok = False
        if not ok:
            break
        steps = E.complete(steps, nxt.id, _now(), by=f"auto:{nxt.done_when}")
        audit.record(
            db,
            actor="system",
            action="guided_plan.step_done",
            entity_type="guided_plan",
            entity_id=str(row.id),
            summary=f"Step {nxt.n} done: {nxt.title}",
            summary_el=f"Ολοκληρώθηκε το βήμα {nxt.n}: {nxt.title_el}",
            details={"step": nxt.id, "by": f"auto:{nxt.done_when}"},
        )
        _after(db, row, nxt)
        changed = True
    if changed:
        _save_steps(row, steps)
    return changed


def get(db: Session, plan_id: int) -> GuidedPlan:
    row = db.get(GuidedPlan, plan_id)
    if row is None:
        raise PlanError(404, "Plan not found", "Το πλάνο δεν βρέθηκε")
    return row


def list_rows(db: Session, workspace: str | None = None) -> list[GuidedPlan]:
    q = select(GuidedPlan).order_by(GuidedPlan.id.desc())
    if workspace:
        q = q.where(GuidedPlan.workspace == workspace)
    rows = list(db.scalars(q).all())
    for r in rows:
        sync(db, r)
    return rows


def active(db: Session, workspace: str = "business") -> GuidedPlan | None:
    return next((r for r in list_rows(db, workspace) if r.status == "active"), None)


def complete_step(db: Session, row: GuidedPlan, step_id: str, actor: str = "user") -> GuidedPlan:
    if row.status != "active":
        raise PlanError(409, "This plan is closed", "Αυτό το πλάνο έχει κλείσει")
    steps = steps_of(row)
    target = next((s for s in steps if s.id == step_id), None)
    if target is None:
        raise PlanError(404, "Step not found", "Το βήμα δεν βρέθηκε")
    if target.status == "done":
        return row
    try:
        steps = E.complete(steps, step_id, _now(), by=actor)
    except E.StepLocked:
        nxt = E.next_step(steps)
        raise PlanError(
            409,
            f"Do step {nxt.n} first: {nxt.title}" if nxt else "This step is locked",
            f"Κάντε πρώτα το βήμα {nxt.n}: {nxt.title_el}" if nxt else "Το βήμα είναι κλειδωμένο",
        ) from None
    _save_steps(row, steps)
    audit.record(
        db,
        actor=actor,
        action="guided_plan.step_done",
        entity_type="guided_plan",
        entity_id=str(row.id),
        summary=f"Step {target.n} done: {target.title}",
        summary_el=f"Ολοκληρώθηκε το βήμα {target.n}: {target.title_el}",
        details={"step": step_id, "by": actor},
    )
    _after(db, row, target)
    return row


def cancel(db: Session, row: GuidedPlan) -> GuidedPlan:
    if row.status == "active":
        row.status = "cancelled"
        audit.record(
            db,
            actor="user",
            action="guided_plan.cancelled",
            entity_type="guided_plan",
            entity_id=str(row.id),
            summary=f"Plan stopped: {row.data.get('title', '')}",
            summary_el=f"Το πλάνο σταμάτησε: {row.data.get('title_el', '')}",
        )
    return row


def plan_out(row: GuidedPlan) -> dict[str, Any]:
    steps = steps_of(row)
    done, total = E.progress(steps)
    nxt = E.next_step(steps)
    d = row.data or {}
    return {
        "id": row.id,
        "kind": row.kind,
        "workspace": row.workspace,
        "status": row.status,
        "title": d.get("title", ""),
        "title_el": d.get("title_el", ""),
        "summary": d.get("summary", ""),
        "summary_el": d.get("summary_el", ""),
        "source": d.get("source", ""),
        "context": d.get("context", {}),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "done": done,
        "total": total,
        "next_step_id": nxt.id if nxt else None,
        "steps": [
            {**s.model_dump(mode="json"), "who_label": E.WHO_WORDS[s.who][0],
             "who_label_el": E.WHO_WORDS[s.who][1]}
            for s in steps
        ],
    }  # fmt: skip


def next_out(db: Session, workspace: str = "business") -> dict[str, Any] | None:
    """The active plan's next step, for Home and the assistant."""
    row = active(db, workspace)
    if row is None:
        return None
    out = plan_out(row)
    step = next((s for s in out["steps"] if s["id"] == out["next_step_id"]), None)
    if step is None:
        return None
    return {"plan_id": row.id, "title": out["title"], "title_el": out["title_el"],
            "done": out["done"], "total": out["total"], "step": step}  # fmt: skip
