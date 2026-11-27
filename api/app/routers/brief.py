"""Weekly brief: the Monday-morning note Tameio sends the owner (previewed in the app)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app import brief
from app.config import get_settings
from app.db import get_db
from app.forecast import service
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/brief", tags=["brief"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
WeekQ = Annotated[
    int | None,
    Query(ge=0, le=brief.WEEKS_AHEAD, description="0 = this week; omit for the next brief"),
]
LangQ = Annotated[
    Literal["en", "el"] | None, Query(description="Defaults to the business profile language")
]


async def _compose(
    db: Session, bank: BankClient, jinius: JiniusClient, week: int | None, lang: str | None
) -> brief.BriefOut:
    conn = active_connection(db)
    try:
        inputs = await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    language = lang or brief.profile_language(db, get_settings().today())
    return brief.compose(db, inputs, week, language)  # type: ignore[arg-type]


@router.get("", response_model=brief.BriefOut)
async def get_brief(
    db: DbDep, bank: BankDep, jinius: JiniusDep, week: WeekQ = None, lang: LangQ = None
) -> brief.BriefOut:
    return await _compose(db, bank, jinius, week, lang)


@router.get("/email.txt", response_class=PlainTextResponse)
async def get_brief_text(
    db: DbDep, bank: BankDep, jinius: JiniusDep, week: WeekQ = None, lang: LangQ = None
) -> str:
    return brief.to_text(await _compose(db, bank, jinius, week, lang))
