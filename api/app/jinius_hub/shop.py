"""J4: a Jinius Marketplace shop draft in one tap (the growth plan's "Sell on Jinius Marketplace").

The draft lists what the bakery sells (bread, pastries, Christmas boxes, catering trays; prices
from the scenario's product list). Creating it is the owner's tap, audited; Jinius reviews a
draft before it goes live, so nothing is sold and the forecast doesn't change.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app import audit
from app.demo.scenario import PRODUCTS
from app.integrations.jinius.base import JiniusClient, Shop, ShopDraft, ShopProduct
from app.jinius_hub.text import MOCK_NOTE, MOCK_NOTE_EL, business


class ShopError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def draft(db: Session) -> ShopDraft:
    biz = business(db)
    return ShopDraft(
        name=biz["name"],
        name_el=biz["name_el"],
        city=biz["city"],
        products=[
            ShopProduct(
                product_id=p["id"],
                name=p["name"],
                name_el=p["name_el"],
                unit=p["unit"],
                unit_el=p["unit_el"],
                price_cents=p["price_cents"],
            )
            for p in PRODUCTS
        ],
    )


def _out(shop: Shop | None, d: ShopDraft) -> dict[str, Any]:
    return {
        "shop": shop.model_dump(mode="json") if shop else None,
        "draft": d.model_dump(mode="json"),
        "source_note": MOCK_NOTE,
        "source_note_el": MOCK_NOTE_EL,
    }


async def get(db: Session, jinius: JiniusClient) -> dict[str, Any]:
    return _out(await jinius.get_shop(), draft(db))


async def create(db: Session, jinius: JiniusClient) -> dict[str, Any]:
    if await jinius.get_shop():
        raise ShopError(409, "Your shop draft already exists")
    d = draft(db)
    shop = await jinius.create_shop(d)
    audit.record(
        db,
        actor="user",
        action="jinius.shop.created",
        entity_type="jinius_shop",
        entity_id=shop.shop_id,
        summary=f"Created a Jinius Marketplace shop draft with {len(shop.products)} products",
        summary_el=(
            f"Δημιουργήθηκε προσχέδιο καταστήματος στο Jinius Marketplace με "
            f"{len(shop.products)} προϊόντα"
        ),
        details={
            "products": [p.product_id for p in shop.products],
            "status": shop.status,
            "proposed_by": "growth_plan",
            "mock": True,
        },
    )
    db.commit()
    return _out(shop, d) | {
        "message": "Your shop draft is ready. Jinius reviews it before it goes live.",
        "message_el": (
            "Το προσχέδιο του καταστήματός σας είναι έτοιμο. Το Jinius το ελέγχει πριν δημοσιευτεί."
        ),
    }
