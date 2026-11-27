"""J3: a quote request goes out as a Jinius tender, replies come back, Pyxis proposes the winner.

- "Request a quote via Jinius" on a cost cut (POST /offers/savings/{id}/switch) opens a tender
  inviting the picked supplier plus up to two other marketplace suppliers of the same product: the
  closest same-quality one and the cheapest one that isn't the same quality (so the comparison
  shows why price alone doesn't decide).
- Replies are compared with the offers engine's same-quality rules against what is bought today.
  The winner is the cheapest same-quality reply below today's price (then faster delivery).
- Awarding is the owner's tap: Jinius is told, the award is audited. It is not an order or a
  payment, so the forecast and the cash plan never change.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app import audit
from app.agents.text import eur
from app.integrations.jinius.base import (
    JiniusClient,
    JiniusUnavailable,
    Tender,
    TenderInvitee,
    TenderRequest,
)
from app.integrations.offers.base import Offer, OffersProvider
from app.jinius_hub import state as local
from app.jinius_hub.text import MOCK_NOTE, MOCK_NOTE_EL
from app.offers import engine as offers

log = logging.getLogger(__name__)
MAX_OTHERS = 2


class TenderError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


# ---- Opening a tender ---------------------------------------------------------------------------
def invitees_for(item: dict[str, Any], provider: OffersProvider) -> list[TenderInvitee]:
    """The picked supplier first, then the closest same-quality alternative and the cheapest one
    that is not the same quality (same product: same unit, same grade when there is one)."""
    cur = Offer(**item["current"])
    cand = Offer(**item["candidate"])
    grade = cur.quality.get("grade")
    pool = [
        o
        for o in provider.search("", item["category"], "business")
        if o.id not in (cand.id, cur.id)
        and o.unit == cur.unit
        and o.supplier not in (cand.supplier, cur.supplier)
        and (not grade or o.quality.get("grade") == grade)
    ]
    same = [o for o in pool if offers.same_quality(cur, o)["same_quality"]]
    other = [o for o in pool if o not in same]
    picks: list[Offer] = []
    if same:
        picks.append(
            min(same, key=lambda o: (abs(o.unit_price_cents - cand.unit_price_cents), o.id))
        )
    if other:
        picks.append(min(other, key=lambda o: (o.unit_price_cents, o.id)))
    for o in sorted(pool, key=lambda o: (o.unit_price_cents, o.id)):  # fill up to 3 suppliers
        if len(picks) >= MAX_OTHERS:
            break
        if o not in picks:
            picks.append(o)
    return [
        TenderInvitee(offer_id=o.id, supplier=o.supplier, listing=o.model_dump())
        for o in [cand, *picks[:MAX_OTHERS]]
    ]


async def open_for_switch(
    db: Session, jinius: JiniusClient, provider: OffersProvider, item: dict[str, Any]
) -> Tender | None:
    """After a quote request on a business cost cut: publish the tender. A Jinius failure never
    undoes the quote request (it is already recorded); it is logged and the item has no tender."""
    if item["category"] not in offers.current_categories("business"):
        return None
    cand = item["candidate"]
    units = int(item["units_per_year"])
    request = TenderRequest(
        reference=item["id"],
        category=item["category"],
        title=f"{item['label'][:1].upper()}{item['label'][1:]}, {units:,} a year ({cand['unit']})",
        title_el=(
            f"{item['label_el'][:1].upper()}{item['label_el'][1:]}, "
            f"{f'{units:,}'.replace(',', '.')} τον χρόνο ({cand['unit_el']})"
        ),
        quantity=units,
        unit=cand["unit"],
        unit_el=cand["unit_el"],
        invitees=invitees_for(item, provider),
    )
    try:
        tender = await jinius.create_tender(request)
    except JiniusUnavailable:
        log.info("Jinius tender not opened for %s: no Jinius gateway", item["id"])
        return None
    st = local.read(db)
    st["tenders"][tender.tender_id] = {
        "saving_id": item["id"],
        "current": item["current"],
        "units_per_year": units,
        "label": item["label"],
        "label_el": item["label_el"],
    }
    local.save(db, st)
    names = [i.supplier for i in tender.invitees]
    audit.record(
        db,
        actor="agent:procurement",
        action="jinius.tender.opened",
        entity_type="jinius_tender",
        entity_id=tender.tender_id,
        summary=f"Jinius tender {tender.tender_id} for {item['label']}: asked {', '.join(names)}",
        summary_el=(
            f"Διαγωνισμός Jinius {tender.tender_id} για {item['label_el']}: "
            f"ζητήθηκε προσφορά από {', '.join(names)}"
        ),
        details={"saving_id": item["id"], "invitees": names, "mock": True},
    )
    db.commit()
    return tender


# ---- Comparing replies --------------------------------------------------------------------------
def _unit_price(cents: int, unit: str, lang: str) -> str:
    return f"{eur(cents, lang)}/{unit}"


def compare(t: Tender, ctx: dict[str, Any]) -> dict[str, Any]:
    """Each reply checked against what is bought today; the recommended winner, if any."""
    cur = Offer(**ctx["current"])
    units = int(ctx["units_per_year"])
    listing = {i.offer_id: i.listing for i in t.invitees}
    rows = []
    for r in t.replies:
        o = Offer(
            **{
                **listing.get(r.offer_id, {}),
                "unit_price_cents": r.unit_price_cents,
                "delivery_days": r.delivery_days,
            }
        )
        sq = offers.same_quality(cur, o)
        rows.append(
            {
                "reply_id": r.reply_id,
                "offer_id": r.offer_id,
                "supplier": r.supplier,
                "unit_price_cents": r.unit_price_cents,
                "delivery_days": r.delivery_days,
                "rating": o.rating,
                "same_quality": sq["same_quality"],
                "reasons": sq["reasons"],
                "reasons_el": sq["reasons_el"],
                "saving_year_cents": units * (cur.unit_price_cents - r.unit_price_cents),
                "received_at": r.received_at.isoformat(),
            }
        )
    rows.sort(key=lambda r: (r["unit_price_cents"], r["delivery_days"], r["reply_id"]))
    eligible = [
        r for r in rows if r["same_quality"] and r["unit_price_cents"] < cur.unit_price_cents
    ]
    winner = eligible[0] if eligible else None
    cheapest = rows[0] if rows else None
    out: dict[str, Any] = {
        "current_supplier": cur.supplier,
        "current_unit_price_cents": cur.unit_price_cents,
        "replies": rows,
        "winner_reply_id": winner["reply_id"] if winner else None,
        "cheapest_reply_id": cheapest["reply_id"] if cheapest else None,
        "saving_year_cents": winner["saving_year_cents"] if winner else 0,
        "recommendation": None,
        "recommendation_el": None,
    }
    if not rows:
        return out
    if winner is None:
        out["recommendation"] = (
            f"No reply is both the same quality and cheaper than {cur.supplier}: keep buying "
            f"from them."
        )
        out["recommendation_el"] = (
            f"Καμία προσφορά δεν είναι ίδιας ποιότητας και φθηνότερη από την {cur.supplier}: "
            f"συνεχίστε μαζί της."
        )
        return out
    u, u_el = t.unit, t.unit_el
    days = winner["delivery_days"]
    en = (
        f"Award {winner['supplier']}: {_unit_price(winner['unit_price_cents'], u, 'en')}, the same "
        f"quality, delivery in {days} day{'s' if days != 1 else ''}, about "
        f"{eur(winner['saving_year_cents'])} a year less than {cur.supplier}."
    )
    el = (
        f"Ανάθεση στην {winner['supplier']}: "
        f"{_unit_price(winner['unit_price_cents'], u_el, 'el')}, "
        f"ίδια ποιότητα, παράδοση σε {days} {'ημέρες' if days != 1 else 'ημέρα'}, περίπου "
        f"{eur(winner['saving_year_cents'], 'el')} λιγότερα τον χρόνο από την {cur.supplier}."
    )
    if cheapest and cheapest["reply_id"] != winner["reply_id"] and not cheapest["same_quality"]:
        misses = [x for x in cheapest["reasons"] if ":" in x or x.startswith(("No ", "Grade"))]
        misses_el = [
            x for x in cheapest["reasons_el"] if ":" in x or x.startswith(("Χωρίς", "Κατηγορία"))
        ]
        en += (
            f" {cheapest['supplier']} quoted less "
            f"({_unit_price(cheapest['unit_price_cents'], u, 'en')}) but isn't the same quality"
            + (f": {'; '.join(misses)}." if misses else ".")
        )
        el += (
            f" Η {cheapest['supplier']} έδωσε χαμηλότερη τιμή "
            f"({_unit_price(cheapest['unit_price_cents'], u_el, 'el')}) αλλά δεν είναι ίδιας "
            f"ποιότητας" + (f": {'· '.join(misses_el)}." if misses_el else ".")
        )
    out["recommendation"], out["recommendation_el"] = en, el
    return out


def _timeline(t: Tender, cmp: dict[str, Any]) -> list[dict[str, Any]]:
    replies_at = t.replies[0].received_at.isoformat() if t.replies else None
    winner = next((r for r in cmp["replies"] if r["reply_id"] == cmp["winner_reply_id"]), None)
    awarded = next((r for r in cmp["replies"] if r["reply_id"] == t.awarded_reply_id), None)
    n, k = len(t.invitees), len(t.replies)
    return [
        {
            "key": "sent",
            "done": True,
            "at": t.created_at.isoformat(),
            "label": f"Sent to {n} suppliers on Jinius Tenders",
            "label_el": f"Στάλθηκε σε {n} προμηθευτές στο Jinius Tenders",
        },
        {
            "key": "replies",
            "done": k > 0,
            "at": replies_at,
            "label": f"{k} replies received" if k else "Waiting for replies",
            "label_el": f"Ήρθαν {k} απαντήσεις" if k else "Αναμονή για απαντήσεις",
        },
        {
            "key": "compared",
            "done": k > 0,
            "at": replies_at,
            "label": (
                f"Pyxis recommends {winner['supplier']}"
                if winner
                else ("No better offer" if k else "Pyxis compares price and quality")
            ),
            "label_el": (
                f"Η Pyxis προτείνει την {winner['supplier']}"
                if winner
                else ("Καμία καλύτερη προσφορά" if k else "Η Pyxis συγκρίνει τιμή και ποιότητα")
            ),
        },
        {
            "key": "awarded",
            "done": t.status == "awarded",
            "at": t.awarded_at.isoformat() if t.awarded_at else None,
            "label": f"Awarded to {awarded['supplier']}" if awarded else "Award (your approval)",
            "label_el": (
                f"Ανατέθηκε στην {awarded['supplier']}"
                if awarded
                else "Ανάθεση (με την έγκρισή σας)"
            ),
        },
    ]


def tender_out(t: Tender, ctx: dict[str, Any] | None) -> dict[str, Any]:
    ctx = ctx or {}
    cmp = (
        compare(t, ctx)
        if ctx.get("current")
        else {"replies": [], "winner_reply_id": None, "saving_year_cents": 0}
    )
    wait = max(0, int((t.replies_due_at - datetime.now(UTC)).total_seconds()))
    return {
        "tender_id": t.tender_id,
        "saving_id": ctx.get("saving_id", t.reference),
        "category": t.category,
        "title": t.title,
        "title_el": t.title_el,
        "label": ctx.get("label", t.title),
        "label_el": ctx.get("label_el", t.title_el),
        "unit": t.unit,
        "unit_el": t.unit_el,
        "quantity": t.quantity,
        "status": t.status,
        "created_at": t.created_at.isoformat(),
        "replies_due_at": t.replies_due_at.isoformat(),
        "seconds_to_replies": wait if t.status == "open" else 0,
        "invitees": [i.supplier for i in t.invitees],
        "awarded_reply_id": t.awarded_reply_id,
        "awarded_at": t.awarded_at.isoformat() if t.awarded_at else None,
        "comparison": cmp,
        "timeline": _timeline(t, cmp),
    }


async def list_out(db: Session, jinius: JiniusClient) -> dict[str, Any]:
    ctxs = local.read(db)["tenders"]
    items = [tender_out(t, ctxs.get(t.tender_id)) for t in await jinius.list_tenders()]
    return {
        "items": items,
        "open": sum(1 for i in items if i["status"] == "open"),
        "replies_in": sum(1 for i in items if i["status"] == "replies_in"),
        "awarded": sum(1 for i in items if i["status"] == "awarded"),
        "awarded_year_cents": sum(
            next(
                (
                    r["saving_year_cents"]
                    for r in i["comparison"]["replies"]
                    if r["reply_id"] == i["awarded_reply_id"]
                ),
                0,
            )
            for i in items
            if i["status"] == "awarded"
        ),
        "source_note": MOCK_NOTE,
        "source_note_el": MOCK_NOTE_EL,
    }


async def _get(db: Session, jinius: JiniusClient, tender_id: str) -> dict[str, Any]:
    for i in (await list_out(db, jinius))["items"]:
        if i["tender_id"] == tender_id:
            return i
    raise TenderError(404, "No such tender")


async def simulate(db: Session, jinius: JiniusClient, tender_id: str) -> dict[str, Any]:
    """Demo control: the suppliers' replies arrive now instead of in a minute."""
    item = await _get(db, jinius, tender_id)
    if item["status"] != "open":
        return item
    await jinius.simulate_replies(tender_id)
    return await _get(db, jinius, tender_id)


async def award(
    db: Session, jinius: JiniusClient, tender_id: str, reply_id: str | None = None
) -> dict[str, Any]:
    """Award the tender (default: Pyxis's recommendation) after the owner's tap, audited."""
    item = await _get(db, jinius, tender_id)
    if item["status"] == "awarded":
        raise TenderError(409, "Already awarded")
    if item["status"] != "replies_in":
        raise TenderError(409, "No replies yet")
    cmp = item["comparison"]
    reply_id = reply_id or cmp["winner_reply_id"]
    reply = next((r for r in cmp["replies"] if r["reply_id"] == reply_id), None)
    if reply is None:
        raise TenderError(404 if reply_id else 409, "No such reply" if reply_id else "No winner")
    await jinius.award_tender(tender_id, reply["reply_id"])
    price_en = _unit_price(reply["unit_price_cents"], item["unit"], "en")
    price_el = _unit_price(reply["unit_price_cents"], item["unit_el"], "el")
    audit.record(
        db,
        actor="user",
        action="jinius.tender.awarded",
        entity_type="jinius_tender",
        entity_id=tender_id,
        summary=f"Awarded Jinius tender {tender_id} to {reply['supplier']} at {price_en}",
        summary_el=f"Ανάθεση διαγωνισμού Jinius {tender_id} στην {reply['supplier']}, {price_el}",
        details={
            "reply_id": reply["reply_id"],
            "supplier": reply["supplier"],
            "unit_price_cents": reply["unit_price_cents"],
            "saving_year_cents": reply["saving_year_cents"],
            "recommended": reply["reply_id"] == cmp["winner_reply_id"],
            "proposed_by": "agent:procurement",
            "mock": True,
        },
    )
    db.commit()
    out = await _get(db, jinius, tender_id)
    return out | {
        "message": f"Awarded to {reply['supplier']} on Jinius Tenders. Nothing is paid yet.",
        "message_el": (
            f"Ανατέθηκε στην {reply['supplier']} μέσω Jinius Tenders. Δεν έγινε καμία πληρωμή."
        ),
    }
