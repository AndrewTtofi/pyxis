"""Staff get Pyxis free (app/staff/service.py): the owner's side (`/staff`, needs the business
connection) and the employee's public invitation (`/staff/join/{code}`, no login: the code is the
key). Every write is audited.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.routers.bank import active_connection
from app.staff import service
from app.staff.service import StaffError

router = APIRouter(prefix="/staff", tags=["staff"])
DbDep = Annotated[Session, Depends(get_db)]
CODE = r"^[a-f0-9]{8,16}$"


def _err(db: Session, e: StaffError) -> JSONResponse:
    db.rollback()
    return JSONResponse({"detail": e.en, "detail_el": e.el}, status_code=e.status)


class Person(BaseModel):
    id: str = Field(pattern=r"^s\d{1,2}$")
    contact: str = Field(min_length=3, max_length=200)


class InviteIn(BaseModel):
    consent: bool
    people: list[Person] = Field(max_length=50)
    lang: Literal["en", "el"] = "en"


class AccountIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(min_length=8, max_length=20)
    consent: bool


@router.get("")
def overview(db: DbDep):
    active_connection(db)
    out = service.overview(db)
    db.commit()
    return out


@router.post("/invitations")
def invite(body: InviteIn, db: DbDep):
    """The owner's consent tap: invitations (name + the phone or email typed; nothing else)."""
    active_connection(db)
    if body.consent is not True:
        e = StaffError(422, "Consent is needed to invite your staff",
                       "Χρειάζεται συγκατάθεση για να προσκαλέσετε το προσωπικό")  # fmt: skip
        return _err(db, e)
    try:
        return service.invite(db, [p.model_dump() for p in body.people], body.lang)
    except StaffError as e:
        return _err(db, e)


@router.post("/demo-joins")
def demo_joins(db: DbDep):
    """Demo only: the invited staff join (and most open a salary account)."""
    active_connection(db)
    try:
        return service.demo_joins(db)
    except StaffError as e:
        return _err(db, e)


@router.get("/join/{code}")
def join_view(code: str, db: DbDep):
    try:
        out = service.join_view(db, code)
        db.commit()
        return out
    except StaffError as e:
        return _err(db, e)


@router.post("/join/{code}")
def join(code: str, db: DbDep):
    try:
        return service.join(db, code)
    except StaffError as e:
        return _err(db, e)


@router.post("/join/{code}/account")
def open_account(code: str, body: AccountIn, db: DbDep):
    """ "Open my Bank of Cyprus account" (demo): name, phone, consent; no ID numbers."""
    if body.consent is not True:
        e = StaffError(422, "Consent is needed to open the account",
                       "Χρειάζεται συγκατάθεση για το άνοιγμα του λογαριασμού")  # fmt: skip
        return _err(db, e)
    try:
        return service.open_account(db, code, " ".join(body.name.split()), body.phone.strip())
    except StaffError as e:
        return _err(db, e)
