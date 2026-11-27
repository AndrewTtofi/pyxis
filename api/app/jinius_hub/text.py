"""Shared wording for the Jinius features."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.demo.scenario import build_scenario
from app.models import BusinessProfile

MOCK_NOTE = "Jinius (mock until the API is shared)"
MOCK_NOTE_EL = "Jinius (προσομοίωση μέχρι να διατεθεί το API)"


def business(db: Session) -> dict[str, str]:
    """The business and owner names (the profile when saved, else the demo scenario)."""
    biz = build_scenario(get_settings().today()).business
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    name = (row.name if row and row.name else "") or biz["name"]
    owner = (row.owner_name if row and row.owner_name else "") or biz.get("owner", "")
    same = name == biz["name"]
    return {
        "name": name,
        "name_el": biz.get("name_el", name) if same else name,
        "owner": owner,
        "city": (row.city if row and row.city else "") or biz.get("city", "Nicosia"),
    }
