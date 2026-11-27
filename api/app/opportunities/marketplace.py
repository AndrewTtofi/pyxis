"""Personal purchases from the Jinius Marketplace (mock listings in api/data/jinius_marketplace.json).

Search shows matching listings first wherever a personal customer wants to buy something ("Sold by
<merchant> on Jinius Marketplace (mock)"). An order is paid in cash from the personal current
account (audited, it moves the personal balance) or with a Bank of Cyprus smart loan the customer
already has a pre-approval for (app/loans, docs/smart-loans-and-partner-apis.md §1). Each order is
a `partner_item` row (partner "jinius", kind "order") that Jinius sees in its portal and updates.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit
from app.agents.text import day, eur
from app.assistant.intents import normalise
from app.config import get_settings
from app.data import load_data
from app.jinius_hub.text import business
from app.models import PartnerItem, PersonalState
from app.opportunities.service import PARTNER, OpportunityError
from app.partner import store

FILE = "jinius_marketplace.json"
KIND = "order"
ORDER_STATUSES = ("placed", "confirmed", "shipped", "delivered", "cancelled")
# Allowed moves in the Jinius portal (a delivered or cancelled order is final).
NEXT_STATUS = {
    "placed": ("confirmed", "cancelled"),
    "confirmed": ("shipped", "cancelled"),
    "shipped": ("delivered",),
}
# Bank of Cyprus decisions (app/loans) that let a purchase be paid with the loan.
LOAN_OFFERS = ("preapproved", "conditional")
LOAN_ACCEPTED = "accepted"
MOCK_LABEL = (
    "Sold by {m} on Jinius Marketplace (mock)",
    "Πωλείται από {m} στο Jinius Marketplace (προσομοίωση)",
)


@lru_cache
def _raw() -> dict[str, Any]:
    return load_data(FILE)


def listings() -> list[dict[str, Any]]:
    return [dict(x) for x in _raw()["listings"]]


def find_listing(listing_id: str) -> dict[str, Any] | None:
    return next((x for x in listings() if x["id"] == listing_id), None)


def detect_category(text: str) -> str | None:
    t = normalise(text)
    for key, c in _raw()["categories"].items():
        if re.search(c["pattern"], t):
            return key
    return None


def category_label(key: str | None, lang: str) -> str:
    c = _raw()["categories"].get(key or "")
    if not c:
        return key or ""
    return c["label_el"] if lang == "el" else c["label"]


def listing_out(x: dict[str, Any]) -> dict[str, Any]:
    total = x["price_cents"] + x["delivery_fee_cents"]
    return x | {
        "total_cents": total,
        "label": MOCK_LABEL[0].format(m=x["merchant"]),
        "label_el": MOCK_LABEL[1].format(m=x["merchant"]),
        "marketplace": "jinius",
        "mock": True,
    }


def search(q: str, max_cents: int | None = None) -> dict[str, Any]:
    """Listings for a query (category words in English or Greek, or words of the title)."""
    category = detect_category(q)
    words = [w for w in normalise(q).split() if len(w) >= 3]
    found = []
    for x in listings():
        title = normalise(f"{x['title']} {x['title_el']} {x['merchant']}")
        if (category and x["category"] == category) or (
            not category and words and any(w in title for w in words)
        ):
            found.append(x)
    if max_cents is not None:
        found = [x for x in found if x["price_cents"] <= max_cents]
    found.sort(key=lambda x: (x["price_cents"], -x["rating"], x["id"]))
    return {
        "query": q,
        "category": category,
        "category_label": category_label(category, "en"),
        "category_label_el": category_label(category, "el"),
        "items": [listing_out(x) for x in found],
        "source_note": "Jinius Marketplace (mock until the API is shared)",
        "source_note_el": "Jinius Marketplace (προσομοίωση μέχρι να διατεθεί το API)",
    }


# ---- Orders ------------------------------------------------------------------------------------------
def orders(db: Session) -> list[PartnerItem]:
    """Newest first."""
    return store.list_items(db, PARTNER, KIND)


def find_order(db: Session, order_id: int) -> PartnerItem:
    return store.get_item(db, PARTNER, KIND, order_id)


def order_out(item: PartnerItem) -> dict[str, Any]:
    d = item.data
    created = item.created_at if item.created_at.tzinfo else item.created_at.replace(tzinfo=UTC)
    return {
        "id": item.id,
        "ref": item.ref,
        "status": item.status,
        "listing": d.get("listing"),
        "amount_cents": d.get("amount_cents"),
        "pay_with": d.get("pay_with"),
        "application_id": d.get("application_id"),
        "delivery_by": d.get("delivery_by"),
        "buyer": d.get("buyer"),
        "history": (item.decision or {}).get("history", []),
        "placed_at": created.isoformat(),
        "label": MOCK_LABEL[0].format(m=d.get("listing", {}).get("merchant", "")),
        "label_el": MOCK_LABEL[1].format(m=d.get("listing", {}).get("merchant", "")),
        "merchant_payment": merchant_payment(d),
        "instalments": d.get("instalments"),
    }


def merchant_payment(d: dict[str, Any]) -> dict[str, Any]:
    """How the merchant on Jinius got paid: by the customer (cash) or in full, upfront, by Bank of
    Cyprus (a smart loan or checkout instalments)."""
    boc = d.get("pay_with") in ("loan", "instalments")
    amount = int(d.get("amount_cents") or 0)
    return {
        "by": "boc" if boc else "customer",
        "status": "paid_in_full",
        "amount_cents": amount,
        "label_en": "Paid in full by Bank of Cyprus" if boc else "Paid in full by the customer",
        "label_el": "Εξοφλήθηκε πλήρως από την Τράπεζα Κύπρου" if boc
        else "Εξοφλήθηκε πλήρως από τον πελάτη",
    }  # fmt: skip


def _loan(db: Session, application_id: str, total: int) -> dict[str, Any]:
    """A Bank of Cyprus smart-loan application (app/loans) that covers the purchase: pre-approved
    or conditional (status "decided"), or already accepted, and not used by another order."""
    rows = store.list_items(db, "boc", "loan_application")
    app_row = next((r for r in rows if application_id in (r.ref, str(r.id))), None)
    if app_row is None:
        raise OpportunityError(
            409, "No Bank of Cyprus loan application with that id",
            "Δεν υπάρχει αίτηση δανείου Τράπεζας Κύπρου με αυτόν τον αριθμό",
        )  # fmt: skip
    d = app_row.decision or {}
    offer = d.get("decision") in LOAN_OFFERS and app_row.status in (store.DECIDED, LOAN_ACCEPTED)
    if not offer:
        raise OpportunityError(
            409, "The loan application isn't pre-approved yet",
            "Η αίτηση δανείου δεν έχει προεγκριθεί ακόμα",
        )  # fmt: skip
    amount = int(d.get("amount_cents") or 0)
    if amount < total:
        raise OpportunityError(
            409, f"The loan ({eur(amount)}) doesn't cover {eur(total)}",
            f"Το δάνειο ({eur(amount, 'el')}) δεν καλύπτει {eur(total, 'el')}",
        )  # fmt: skip
    if any(
        o.data.get("application_id") == app_row.ref and o.status != "cancelled" for o in orders(db)
    ):
        raise OpportunityError(
            409, "That loan already paid for another order",
            "Αυτό το δάνειο χρησιμοποιήθηκε ήδη για άλλη παραγγελία",
        )  # fmt: skip
    return {"ref": app_row.ref, "id": app_row.id, "status": app_row.status, "amount_cents": amount}


def _personal(db: Session):
    """The personal state row and the current-account balance (same rules as the personal router)."""
    from app.personal import engine as personal_engine
    from app.routers import personal as personal_router

    row, state = personal_router._load(db)
    have = personal_engine.balances(state, personal_router._sc())["cur"]
    return row, state, have


def personal_balance(db: Session) -> int | None:
    """The personal current-account balance for search results (None if it can't be read)."""
    from app import sources
    from app.personal import engine as personal_engine
    from app.routers import personal as personal_router

    row = db.get(PersonalState, personal_router.STATE_ID)
    try:
        demo = not sources.is_imported(db, "personal")
        state = personal_engine.normalise(row.data if row else None, demo)
        return personal_engine.balances(state, personal_router._sc())["cur"]
    except Exception:  # noqa: BLE001 - a display hint only
        return None


def place(db: Session, listing_id: str, pay_with: str, application_id: str | None) -> PartnerItem:
    """Place an order with the merchant on Jinius. The caller schedules the partner webhook."""
    x = find_listing(listing_id)
    if x is None:
        raise OpportunityError(404, "No such listing", "Δεν βρέθηκε η αγγελία")
    total = x["price_cents"] + x["delivery_fee_cents"]
    row, state, have = _personal(db)
    loan: dict[str, Any] | None = None
    if pay_with == "cash":
        if total > have:
            raise OpportunityError(
                409, f"Your current account can't cover {eur(total)} (available: {eur(have)})",
                f"Ο τρεχούμενος λογαριασμός σας δεν καλύπτει {eur(total, 'el')} "
                f"(διαθέσιμα: {eur(have, 'el')})",
            )  # fmt: skip
    elif pay_with in ("loan", "instalments"):
        if not application_id:
            raise OpportunityError(
                409, "Get a Bank of Cyprus pre-approval first", "Χρειάζεται πρώτα προέγκριση από την Τράπεζα Κύπρου"
            )  # fmt: skip
        loan = _loan(db, application_id, total)
    else:
        raise OpportunityError(422, "pay_with must be cash, loan or instalments")
    today = get_settings().today("personal")
    delivery_by = (today + timedelta(days=int(x["delivery_days"]))).isoformat()
    owner = business(db)["owner"] or "Customer"
    instalments = None
    if pay_with == "instalments" and loan:
        app_row = store.get_item(db, "boc", "loan_application", int(loan["id"]))
        dec = app_row.decision or {}
        instalments = {"count": int(dec.get("term_months") or 0),
                       "monthly_cents": int(dec.get("monthly_cents") or 0),
                       "apr": dec.get("apr"),
                       "first_date": next((ln["first_date"] for ln in state.get("loans", [])
                                           if ln.get("ref") == app_row.ref), None),
                       "merchant_paid_at": datetime.now(UTC).isoformat()}  # fmt: skip
    item = store.create_item(
        db,
        partner=PARTNER,
        kind=KIND,
        workspace="personal",
        status="placed",
        summary=f"Sent a Jinius Marketplace order for {x['id']} to Jinius",
        data={
            "listing": {
                k: x[k]
                for k in (
                    "id",
                    "title",
                    "title_el",
                    "category",
                    "merchant",
                    "merchant_city",
                    "price_cents",
                    "delivery_fee_cents",
                    "delivery_days",
                    "rating",
                )
            },  # fmt: skip
            "amount_cents": total,
            "pay_with": pay_with,
            "application_id": loan["ref"] if loan else None,
            "delivery_by": delivery_by,
            # Only what the merchant needs: a first name and the delivery city, no ID or statements.
            "buyer": {"name": owner.split()[0], "city": "Nicosia"},
            "consent": {
                "at": datetime.now(UTC).isoformat(),
                "shared": ["order", "first_name", "delivery_city", "payment_method"],
            },  # fmt: skip
            "instalments": instalments,
        },
    )
    item.decision = {
        "history": [{"status": "placed", "at": datetime.now(UTC).isoformat(), "by": "customer"}]
    }
    if pay_with == "cash":
        state["moves"]["cur"] = state["moves"].get("cur", 0) - total
        row.data = state
        flag_modified(row, "data")
    ref = loan["ref"] if loan else ""
    how, how_el = {
        "cash": ("in cash", "με μετρητά"),
        "loan": (f"with Bank of Cyprus loan {ref}", f"με δάνειο Τράπεζας Κύπρου {ref}"),
        "instalments": (f"in {instalments['count'] if instalments else ''} Bank of Cyprus "
                        f"instalments ({ref}); the merchant is paid in full by Bank of Cyprus",
                        f"σε {instalments['count'] if instalments else ''} δόσεις Τράπεζας Κύπρου "
                        f"({ref})· ο έμπορος εξοφλείται από την Τράπεζα Κύπρου"),
    }[pay_with]  # fmt: skip
    audit.record(
        db,
        actor="user",
        action="marketplace.order.placed",
        entity_type="partner_item",
        entity_id=item.ref,
        summary=f"Ordered {x['title']} from {x['merchant']} on Jinius Marketplace ({eur(total)}, "
        f"{how}); delivery by {day(today + timedelta(days=int(x['delivery_days'])))}",
        summary_el=f"Παραγγελία {x['title_el']} από {x['merchant']} στο Jinius Marketplace "
        f"({eur(total, 'el')}, {how_el})",
        details={"ref": item.ref, "listing_id": x["id"], "amount_cents": total, "pay_with": pay_with,
                 "loan": loan, "balance_before_cents": have,
                 "balance_after_cents": have - total if pay_with == "cash" else have},
    )  # fmt: skip
    db.commit()
    return item


def update_status(db: Session, item: PartnerItem, status: str, note: str) -> PartnerItem:
    """Jinius (the merchant) moves an order on. A cancelled cash order is refunded."""
    allowed = NEXT_STATUS.get(item.status, ())
    if status not in allowed:
        raise OpportunityError(409, f"Can't move an order from {item.status} to {status}")
    before = item.status
    item.status = status
    hist = list((item.decision or {}).get("history", []))
    hist.append(
        {
            "status": status,
            "at": datetime.now(UTC).isoformat(),
            "by": "partner:jinius",
            "note": note,
        }
    )
    item.decision = {**(item.decision or {}), "history": hist}
    flag_modified(item, "decision")
    refund = 0
    if status == "cancelled" and item.data.get("pay_with") == "cash":
        from app.routers import personal as personal_router

        row = db.get(PersonalState, personal_router.STATE_ID)
        if row is not None:
            refund = int(item.data.get("amount_cents") or 0)
            data = dict(row.data)
            moves = dict(data.get("moves") or {})
            moves["cur"] = moves.get("cur", 0) + refund
            data["moves"] = moves
            row.data = data
            flag_modified(row, "data")
    listing = item.data.get("listing", {})
    audit.record(
        db,
        actor=f"partner:{PARTNER}",
        action="jinius.order.status",
        entity_type="partner_item",
        entity_id=item.ref,
        summary=f"{listing.get('merchant', 'Merchant')} marked {item.ref} {status}"
        + (f" (refunded {eur(refund)})" if refund else ""),
        summary_el=f"Το {listing.get('merchant', '')} ενημέρωσε την παραγγελία {item.ref}: {status}",
        details={"from": before, "to": status, "note": note, "refund_cents": refund},
    )
    db.commit()
    return item
