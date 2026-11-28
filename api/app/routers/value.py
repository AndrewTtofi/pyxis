"""Money Pyxis found you (`GET /value`): what the owner approved, in euros a year, and what more is
waiting. Read only; see app/value.py for what is counted and docs/value-api.md for the contract."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import value
from app.db import get_db
from app.forecast import service
from app.integrations import factory
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.routers.bank import _bank_error, active_connection

router = APIRouter(tags=["value"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]


@router.get("/value")
async def get_value(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    workspace: Annotated[Literal["business", "personal"], Query()] = "business",
) -> dict:
    from app.routers import offers as offers_router

    provider = factory.get_offers_provider()
    offers_state = offers_router.read_state(db)
    if workspace == "personal":
        from app.personal import engine as personal_engine
        from app.personal import tips
        from app.routers import personal as personal_router

        _, state = personal_router._load(db)  # the connection check, then the state
        sc = personal_router._sc()
        offers = offers_router.savings_for(db, provider, "personal", offers_state)
        picks = personal_router._picks(db, state)
        out = value.personal(
            personal_engine.suggestions(sc, state),
            tips.tips(sc, state, offers, picks),
            offers,
            value._audit_times(db, value.PERSONAL_ACTIONS),
        )
        db.commit()
        return out

    conn = active_connection(db)
    times = value._audit_times(db, ("offers.switch",))
    found, waiting = value.offer_items(
        offers_router.savings_for(db, provider, "business", offers_state),
        "business",
        times,
        "/offers",
    )
    try:
        inputs = await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    interest, sooner = value.interest_item(db, inputs)
    growth = await value.growth_item(db, inputs)
    found += [i for i in (interest, growth) if i]
    return value.summary(found, waiting, sooner)
