"""Bank of Cyprus partner API (docs/partner-api.md): the loan-application queue, the full
application (only what the customer consented to share), the pack, and decisions.

Key auth (`X-Partner-Key`), the "Partner API" tag and the per-request audit come from
app/partner. Opening an application marks it in review, so the demo auto-decision stands back.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.loans import pack, service
from app.partner import PartnerContext, partner_router, require_partner, store

router = partner_router("boc")

DbDep = Annotated[Session, Depends(get_db)]
Ctx = Annotated[PartnerContext, Depends(require_partner("boc"))]


class DecisionIn(BaseModel):
    decision: Literal["preapproved", "conditional", "declined"]
    amount_cents: int = Field(ge=0, le=50_000_000)
    term_months: int = Field(ge=1, le=120)
    apr: float = Field(ge=0, le=0.5)
    conditions: list[Annotated[str, Field(max_length=200)]] = Field(default=[], max_length=10)
    expires_at: date
    reason: str = Field(default="", max_length=500)


@router.get("/applications")
def list_applications(
    ctx: Ctx, db: DbDep, status: Annotated[str | None, Query(max_length=80)] = None
) -> dict:
    """The queue, newest first. `status` = submitted, in_review, decided, accepted (comma-separated)."""
    service.settle_due(db)
    items = store.list_items(db, ctx.partner, service.KIND, status=status)
    return {"applications": [service.app_out(i) for i in items]}


@router.get("/applications/{app_id}")
def get_application(app_id: int, ctx: Ctx, db: DbDep) -> dict:
    """The full application: consent, purpose, amount, risk grade and factors, projections, the
    pack link. Opening a submitted application marks it in review."""
    service.settle_due(db)
    item = store.get_item(db, ctx.partner, service.KIND, app_id)
    if item.status == store.SUBMITTED:
        store.set_status(db, item, store.IN_REVIEW, actor=ctx.actor,
                         summary=f"Bank of Cyprus opened {item.ref} for review",
                         summary_el=f"Η Τράπεζα Κύπρου άνοιξε την αίτηση {item.ref}")  # fmt: skip
        db.commit()
    return service.app_out(item, partner=True)


@router.get(
    "/applications/{app_id}/pack.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def application_pack(
    app_id: int,
    ctx: Ctx,
    db: DbDep,
    bank: Annotated[BankClient, Depends(get_bank_client)],
    jinius: Annotated[JiniusClient, Depends(get_jinius_client)],
    lang: Annotated[Literal["en", "el"] | None, Query()] = None,
) -> Response:
    item = store.get_item(db, ctx.partner, service.KIND, app_id)
    pdf = await pack.build_pdf(db, bank, jinius, item, lang or item.data.get("lang", "en"))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{item.ref.lower()}.pdf"'})  # fmt: skip


@router.post("/applications/{app_id}/decision")
def decide(app_id: int, body: DecisionIn, ctx: Ctx, db: DbDep) -> dict:
    """Pre-approve, approve with conditions or decline. The customer sees it at once."""
    item = store.get_item(db, ctx.partner, service.KIND, app_id)
    service.decide(db, item, decision=body.decision, amount_cents=body.amount_cents,
                   term_months=body.term_months, apr=body.apr, conditions=body.conditions,
                   expires_at=body.expires_at, reason=body.reason, actor=ctx.actor)  # fmt: skip
    db.commit()
    return service.app_out(item, partner=True)
