"""Smart loans, the customer side (docs/smart-loans-and-partner-apis.md §1).

quote (affordability first, Bank of Cyprus options, risk grade) -> application (consent, pack,
sent to the BoC partner queue) -> the bank's decision -> accept (the only step that changes the
forecast). Every write is audited.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db
from app.integrations.bank.base import BankClient
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.loans import pack, service
from app.partner import store

router = APIRouter(prefix="/loans", tags=["loans"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
Workspace = Literal["business", "personal"]
MAX_AMOUNT_CENTS = 50_000_000  # €500,000


class QuoteIn(BaseModel):
    workspace: Workspace = "business"
    purpose: str = Field(min_length=1, max_length=120)
    amount_cents: int = Field(gt=0, le=MAX_AMOUNT_CENTS)
    merchant: str | None = Field(default=None, max_length=120)
    offer_id: str | None = Field(default=None, max_length=64)
    # Personal only: "checkout" (Jinius Marketplace instalments), "mortgage" or "car".
    kind: Literal["general", "checkout", "mortgage", "car"] = "general"
    goal_id: int | None = Field(default=None, ge=1)

    @field_validator("purpose")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Say what the loan is for")
        return v


class ApplyIn(BaseModel):
    workspace: Workspace = "business"
    quote_id: int
    option_id: str = Field(min_length=1, max_length=40)
    consent: bool
    lang: Literal["en", "el"] = "en"


@router.post("/quote", response_model=service.QuoteOut)
async def quote(body: QuoteIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> service.QuoteOut:
    """Affordability verdict, 2–3 indicative Bank of Cyprus options and the risk grade. Nothing
    is shared with the bank."""
    return await service.make_quote(
        db, bank, jinius, workspace=body.workspace, purpose=body.purpose,
        amount_cents=body.amount_cents, merchant=body.merchant, offer_id=body.offer_id,
        kind=body.kind, goal_id=body.goal_id,
    )  # fmt: skip


@router.post("/applications", status_code=201)
async def create_application(
    body: ApplyIn, tasks: BackgroundTasks, db: DbDep, bank: BankDep, jinius: JiniusDep
) -> dict:
    """Consent given: build the pack and send the application to Bank of Cyprus."""
    if body.consent is not True:
        raise HTTPException(status_code=422, detail="Consent is required to send the application")
    item = await service.apply(db, bank, jinius, tasks, workspace=body.workspace,
                               quote_id=body.quote_id, option_id=body.option_id, lang=body.lang)  # fmt: skip
    return service.app_out(item)


@router.get("/applications")
def list_applications(db: DbDep, workspace: Annotated[Workspace | None, Query()] = None) -> dict:
    service.settle_due(db)
    items = store.list_items(db, service.PARTNER, service.KIND, workspace=workspace)
    return {"applications": [service.app_out(i) for i in items]}


@router.get("/applications/{app_id}")
def get_application(app_id: int, db: DbDep) -> dict:
    service.settle_due(db)
    return service.app_out(service.get_app(db, app_id))


@router.post("/applications/{app_id}/accept")
def accept(app_id: int, tasks: BackgroundTasks, db: DbDep) -> dict:
    """Accept the bank's offer: audited; the payout and repayments join the forecast."""
    service.settle_due(db)
    return service.app_out(service.accept(db, service.get_app(db, app_id), tasks))


@router.get(
    "/applications/{app_id}/pack.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def application_pack(
    app_id: int,
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    lang: Annotated[Literal["en", "el"] | None, Query()] = None,
) -> Response:
    item = service.get_app(db, app_id)
    chosen = lang or item.data.get("lang", "en")
    pdf = await pack.build_pdf(db, bank, jinius, item, chosen)
    audit.record(db, actor="user", action="loans.pack.download",
                 summary=f"Downloaded the application pack {item.ref}",
                 summary_el=f"Λήψη του φακέλου αίτησης {item.ref}",
                 entity_type="partner_item", entity_id=str(item.id),
                 details={"lang": chosen, "bytes": len(pdf)})  # fmt: skip
    db.commit()
    stamp = get_settings().today().isoformat()
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="pyxis-{item.ref.lower()}-{stamp}.pdf"'})  # fmt: skip
