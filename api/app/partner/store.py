"""The partner queue (`partner_item` table): helpers shared by the BoC and Jinius partner APIs.

Rows are scoped by partner: `get_item(db, "boc", ...)` never returns a Jinius row (404 instead).
The caller commits, so the item and its audit entry land together.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.models import PartnerItem

# Statuses every queue shares. Domains may add their own (e.g. "accepted" for a loan).
SUBMITTED = "submitted"  # waiting for the partner
IN_REVIEW = "in_review"  # an officer opened it in the portal: the demo auto-decision stands back
DECIDED = "decided"


def create_item(
    db: Session,
    *,
    partner: str,
    kind: str,
    data: dict[str, Any],
    workspace: str = "business",
    status: str = SUBMITTED,
    actor: str = "user",
    summary: str = "",
    summary_el: str = "",
) -> PartnerItem:
    """Add an item to a partner's queue (audited as `partner.item.created`). Returns it with its
    id and public `ref` (e.g. `BOC-LOA-0001`) set."""
    item = PartnerItem(partner=partner, kind=kind, workspace=workspace, status=status,
                       data=data, decision={}, ref=uuid.uuid4().hex[:24])  # fmt: skip
    db.add(item)
    db.flush()
    item.ref = f"{partner.upper()}-{kind[:3].upper()}-{item.id:04d}"
    audit.record(db, actor=actor, action="partner.item.created",
                 summary=summary or f"Sent {kind} {item.ref} to {partner}", summary_el=summary_el,
                 entity_type="partner_item", entity_id=str(item.id),
                 details={"partner": partner, "kind": kind, "ref": item.ref})  # fmt: skip
    return item


def get_item(db: Session, partner: str, kind: str, item_id: int) -> PartnerItem:
    """One item of this partner and kind, or 404 (other partners' items are invisible)."""
    item = db.get(PartnerItem, item_id)
    if item is None or item.partner != partner or item.kind != kind:
        raise HTTPException(status_code=404, detail="Not found")
    return item


def list_items(
    db: Session, partner: str, kind: str, status: str | None = None, workspace: str | None = None
) -> list[PartnerItem]:
    """Newest first."""
    q = select(PartnerItem).where(PartnerItem.partner == partner, PartnerItem.kind == kind)
    if status:
        q = q.where(PartnerItem.status.in_(status.split(",")))
    if workspace:
        q = q.where(PartnerItem.workspace == workspace)
    return list(db.scalars(q.order_by(PartnerItem.id.desc())))


def set_status(
    db: Session,
    item: PartnerItem,
    status: str,
    *,
    actor: str,
    decision: dict[str, Any] | None = None,
    summary: str = "",
    summary_el: str = "",
) -> PartnerItem:
    """Move an item to a new status (optionally storing the partner's decision). Audited as
    `partner.item.<status>`."""
    before = item.status
    item.status = status
    if decision is not None:
        item.decision = {**decision, "decided_at": datetime.now(UTC).isoformat(), "by": actor}
    item.updated_at = datetime.now(UTC)
    audit.record(db, actor=actor, action=f"partner.item.{status}",
                 summary=summary or f"{item.ref}: {before} -> {status}", summary_el=summary_el,
                 entity_type="partner_item", entity_id=str(item.id),
                 details={"partner": item.partner, "kind": item.kind, "ref": item.ref,
                          "from": before, "to": status,
                          **({"decision": decision} if decision else {})})  # fmt: skip
    return item


def auto_decision_due(item: PartnerItem, now: datetime | None = None) -> bool:
    """Demo data only: True when the mock partner should decide this item by itself (it is still
    `submitted` and PARTNER_AUTO_DECISION_S has passed). Callers check it lazily on reads."""
    s = get_settings()
    if not s.demo_story or s.partner_auto_decision_s < 0 or item.status != SUBMITTED:
        return False
    created = item.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    now = now or datetime.now(UTC)
    return now - created >= timedelta(seconds=s.partner_auto_decision_s)
