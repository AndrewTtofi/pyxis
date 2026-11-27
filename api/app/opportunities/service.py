"""Jinius sales opportunities: shown to the owner first, sent to Jinius only with consent.

Lifecycle: open -> (owner consents) submitted -> Jinius assesses (approved | needs_info | declined)
-> (owner confirms an approved one) won. The owner can dismiss an open one. Nothing touches the
forecast until the owner confirms an approved opportunity; then its cash flows become audited plan
rows (`PlanAdjustment` kind "opportunity").

Where things live:
- the feed: the mock Jinius feed (app/opportunities/feed.py);
- what was sent to Jinius and its answer: `partner_item` rows (partner "jinius", kind
  "opportunity"), the shared partner queue (app/partner, docs/partner-api.md);
- the owner's own decisions (dismissed, won): `jinius_state` row 3.

Mock assessment (demo data only): an opportunity the feed marks `review: "auto"` (a marketplace
order) is decided by the mock Jinius rules PARTNER_AUTO_DECISION_S after it was sent (on the next
read) unless a Jinius person opened it first; the others wait for the Jinius portal
(/partner/jinius).
"""

from __future__ import annotations

import copy
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit
from app.agents.text import eur
from app.config import get_settings
from app.forecast import service
from app.integrations.bank.base import BankClient
from app.integrations.jinius.base import JiniusClient
from app.jinius_hub.text import MOCK_NOTE, MOCK_NOTE_EL, business
from app.models import JiniusState, PartnerItem, PlanAdjustment
from app.opportunities import assess, feed
from app.partner import store
from app.routers.bank import active_connection

STATE_ROW = 3
PARTNER = "jinius"
KIND = "opportunity"
DECISIONS = ("approved", "needs_info", "declined")
ADJUSTMENT_KIND = "opportunity"

# What the owner agrees to share, listed on the consent step (and stored with the submission).
SHARED = [
    ("order", "The order: buyer, items, value and dates",
     "Η παραγγελία: αγοραστής, είδη, αξία και ημερομηνίες"),
    ("invoice_history", "Your invoice history on Jinius (counts, totals, on-time rate)",
     "Το ιστορικό τιμολογίων σας στο Jinius (πλήθος, σύνολα, συνέπεια πληρωμών)"),
    ("delivery_record", "Your delivery record on the Jinius Marketplace",
     "Το ιστορικό παραδόσεών σας στο Jinius Marketplace"),
    ("forecast", "A summary of your 90-day cash-flow forecast with this order",
     "Σύνοψη της πρόβλεψης ταμειακών ροών 90 ημερών με την παραγγελία"),
    ("risk", "Pyxis's risk grade for this order and its reasons",
     "Τη βαθμολογία κινδύνου της Pyxis για την παραγγελία και τους λόγους"),
]  # fmt: skip
NOT_SHARED = (
    "Not shared: bank statements, ID numbers or other personal data.",
    "Δεν κοινοποιούνται: κινήσεις λογαριασμών, αριθμοί ταυτότητας ή άλλα προσωπικά δεδομένα.",
)


class OpportunityError(Exception):
    def __init__(self, status_code: int, detail: str, detail_el: str = "") -> None:
        super().__init__(detail)
        self.status_code, self.detail, self.detail_el = status_code, detail, detail_el or detail


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# ---- Pyxis-side state (jinius_state row 3) -------------------------------------------------------
def _default() -> dict[str, Any]:
    return {"dismissed": [], "won": {}}


def read_state(db: Session) -> dict[str, Any]:
    row = db.get(JiniusState, STATE_ROW)
    base = _default()
    if row and row.data:
        base.update(copy.deepcopy(row.data))
    return base


def _save_state(db: Session, data: dict[str, Any]) -> None:
    row = db.get(JiniusState, STATE_ROW)
    if row is None:
        try:
            with db.begin_nested():
                db.add(JiniusState(id=STATE_ROW, data=data))
            return
        except IntegrityError:
            row = db.get(JiniusState, STATE_ROW, populate_existing=True)
            assert row is not None
    row.data = data
    flag_modified(row, "data")


# ---- The partner queue (partner_item) ------------------------------------------------------------
def partner_items(db: Session, kind: str = KIND) -> list[PartnerItem]:
    """Oldest first."""
    return list(reversed(store.list_items(db, PARTNER, kind)))


def _by_opportunity(db: Session) -> dict[str, PartnerItem]:
    return {i.data.get("opportunity_id", ""): i for i in partner_items(db)}


def find_item(db: Session, item_id: int, kind: str = KIND) -> PartnerItem:
    """One Jinius item (404 for another partner's or another kind's id)."""
    return store.get_item(db, PARTNER, kind, item_id)


def open_in_portal(db: Session, item: PartnerItem) -> None:
    """A Jinius person opened it: the mock auto-assessment stands back (the caller commits)."""
    if item.status == store.SUBMITTED:
        store.set_status(db, item, store.IN_REVIEW, actor=f"partner:{PARTNER}",
                         summary=f"Jinius opened {item.ref} for review")  # fmt: skip


def assess_item(
    db: Session, item: PartnerItem, decision: str, terms: dict | None, reason: str, by: str
) -> PartnerItem:
    """Record Jinius's assessment (from the portal/API, or the mock rules). The caller commits."""
    if decision not in DECISIONS:
        raise OpportunityError(422, "Unknown decision")
    if item.status not in (store.SUBMITTED, store.IN_REVIEW, "needs_info"):
        raise OpportunityError(409, f"Already {item.status}", "Έχει ήδη αξιολογηθεί")
    item.status = decision
    item.decision = {
        "decision": decision,
        "terms": terms or {},
        "reason": reason,
        "by": by,
        "at": _now().isoformat(),
    }
    flag_modified(item, "decision")
    title = item.data.get("opportunity", {}).get("title", item.ref)
    word = {
        "approved": "approved",
        "needs_info": "asked for more information on",
        "declined": "declined",
    }
    word_el = {
        "approved": "ενέκρινε",
        "needs_info": "ζήτησε περισσότερα στοιχεία για",
        "declined": "απέρριψε",
    }
    audit.record(
        db,
        actor=f"partner:{PARTNER}",
        action="jinius.opportunity.assessed",
        entity_type="partner_item",
        entity_id=item.ref,
        summary=f"Jinius {word[decision]} {item.ref}: {title}",
        summary_el=f"Το Jinius {word_el[decision]} το {item.ref}: "
        f"{item.data.get('opportunity', {}).get('title_el', title)}",
        details={"decision": decision, "terms": terms or {}, "reason": reason, "by": by,
                 "opportunity_id": item.data.get("opportunity_id")},
    )  # fmt: skip
    return item


def auto_assess(db: Session) -> int:
    """The mock Jinius rules for marketplace orders, a few seconds after they were sent."""
    n = 0
    for item in partner_items(db):
        if item.data.get("review") != "auto" or not store.auto_decision_due(item):
            continue
        d = item.data
        grade = d.get("risk", {}).get("grade", "E")
        cap_ok = d.get("capacity", {}).get("ok", False)
        if grade in ("A", "B", "C") and cap_ok:
            terms = d.get("opportunity", {}).get("auto_terms") or {}
            assess_item(db, item, "approved", terms,
                        "Marketplace buyer verified; supplier record and capacity check passed.",
                        "auto")  # fmt: skip
        else:
            assess_item(db, item, "needs_info", {},
                        "Capacity or cash risk: please confirm how the order will be fulfilled.",
                        "auto")  # fmt: skip
        n += 1
    if n:
        db.commit()
    return n


# ---- The owner's view ------------------------------------------------------------------------------
async def _context(db: Session, bank: BankClient, jinius: JiniusClient):
    conn = active_connection(db)
    inputs = await service.gather(conn.subscription_id, bank, jinius)
    adj = service.adjustments_from_db(db, inputs)
    sales = await jinius.list_sales(inputs.today - timedelta(days=120), inputs.today)
    ver = assess.verified(inputs.invoices, sales, inputs.today)
    return inputs, adj, ver


def _status(o: dict, state: dict, item: PartnerItem | None, today: date) -> str:
    if o["id"] in state["won"]:
        return "won"
    if o["id"] in state["dismissed"]:
        return "dismissed"
    if item is not None:
        return item.status
    if o["expires_on"] < today.isoformat():
        return "expired"
    return "open"


def _assessment(item: PartnerItem | None) -> dict | None:
    if item is None or not item.decision:
        return None
    return dict(item.decision)


def _payment_days(item: PartnerItem | None) -> int | None:
    terms = (item.decision or {}).get("terms") or {} if item else {}
    days = terms.get("payment_days")
    return int(days) if isinstance(days, int) and 0 <= days <= 120 else None


def _shared() -> list[dict[str, str]]:
    return [{"key": k, "label": en, "label_el": el} for k, en, el in SHARED]


def _out(o, state, item, inputs, adj, ver) -> dict[str, Any]:
    status = _status(o, state, item, inputs.today)
    won = state["won"].get(o["id"])
    fl = feed.flows(o, _payment_days(item))
    cap = assess.capacity(o, feed.spare_hours_week())
    if won:
        cash = won["cash"]  # its flows are already in the forecast: show what the owner saw
    else:
        cash = assess.cash_effect(inputs, adj, fl)
    rk = assess.risk(o, cap, cash, ver)
    out = {k: v for k, v in o.items() if k not in ("auto_terms",)}
    return out | {
        "status": status,
        "flows": fl,
        "capacity": cap,
        "cash": cash,
        "risk": rk,
        "financing": {
            "needed": cash["needs_financing"],
            "amount_cents": cash["financing_cents"],
            "quote": {
                "workspace": "business",
                "purpose": "opportunity",
                "amount_cents": cash["financing_cents"],
                "merchant": o["buyer"]["name"],
                "offer_id": o["id"],
            },
        },
        "shared": _shared(),
        "not_shared": NOT_SHARED[0],
        "not_shared_el": NOT_SHARED[1],
        "partner_ref": item.ref if item else None,
        "submitted_at": _aware(item.created_at).isoformat() if item else None,
        "assessment": _assessment(item),
        "won": won,
    }


async def list_out(db: Session, bank: BankClient, jinius: JiniusClient) -> dict[str, Any]:
    auto_assess(db)
    inputs, adj, ver = await _context(db, bank, jinius)
    state = read_state(db)
    items = _by_opportunity(db)
    out = [_out(o, state, items.get(o["id"]), inputs, adj, ver) for o in feed.build(inputs.today)]
    order = {"approved": 0, "needs_info": 1, "open": 2, "submitted": 3, "in_review": 3, "won": 4, "declined": 5,
             "dismissed": 6, "expired": 7}  # fmt: skip
    out.sort(key=lambda x: (order.get(x["status"], 9), x["expires_on"]))
    return {
        "as_of": inputs.today.isoformat(),
        "items": out,
        "open": sum(1 for x in out if x["status"] == "open"),
        "waiting": sum(1 for x in out if x["status"] in (store.SUBMITTED, store.IN_REVIEW)),
        "answered": sum(1 for x in out if x["status"] in DECISIONS),
        "auto_assess_seconds": get_settings().partner_auto_decision_s,
        "source_note": MOCK_NOTE,
        "source_note_el": MOCK_NOTE_EL,
    }


async def get_out(db: Session, bank: BankClient, jinius: JiniusClient, opp_id: str) -> dict:
    data = await list_out(db, bank, jinius)
    found = next((x for x in data["items"] if x["id"] == opp_id), None)
    if found is None:
        raise OpportunityError(404, "No such opportunity", "Δεν βρέθηκε η ευκαιρία")
    return found


def _snapshot(db: Session, o: dict, inputs, cash, cap, rk, ver) -> dict[str, Any]:
    """Exactly what Jinius receives: only what the consent step listed."""
    biz = business(db)
    opp = {k: o[k] for k in ("id", "kind", "channel", "title", "title_el", "summary", "summary_el",
                             "buyer", "deliveries", "value_cents", "cost_cents", "margin_cents",
                             "margin_pct", "requested_terms", "received_on", "expires_on")}  # fmt: skip
    opp["auto_terms"] = o.get("auto_terms")
    return {
        "opportunity_id": o["id"],
        "review": o["review"],
        "opportunity": opp,
        "business": {
            "name": biz["name"],
            "city": biz["city"],
            "sector": get_settings().business_sector,
        },
        "verified": ver,
        "forecast": {
            k: cash[k]
            for k in (
                "lowest_without_cents",
                "lowest_without_date",
                "lowest_with_cents",
                "lowest_with_date",
                "up_front_cents",
                "first_cost_date",
                "first_payment_date",
                "needs_financing",
                "financing_cents",
                "snippet",
            )
        },  # fmt: skip
        "capacity": cap,
        "risk": rk,
        "consent": {
            "at": _now().isoformat(),
            "shared": [k for k, _, _ in SHARED],
            "shared_labels": _shared(),
            "as_of": inputs.today.isoformat(),
        },  # fmt: skip
    }


async def accept(
    db: Session, bank: BankClient, jinius: JiniusClient, opp_id: str, consent: bool
) -> tuple[dict[str, Any], PartnerItem]:
    """The owner's consent tap: send the opportunity and the listed data to Jinius."""
    if not consent:
        raise OpportunityError(
            400,
            "Consent is needed to send this to Jinius",
            "Χρειάζεται η συγκατάθεσή σας για αποστολή στο Jinius",
        )
    inputs, adj, ver = await _context(db, bank, jinius)
    o = feed.find(inputs.today, opp_id)
    if o is None:
        raise OpportunityError(404, "No such opportunity", "Δεν βρέθηκε η ευκαιρία")
    state = read_state(db)
    status = _status(o, state, _by_opportunity(db).get(opp_id), inputs.today)
    if status != "open":
        raise OpportunityError(409, f"Already {status}", "Δεν είναι πλέον ανοιχτή")
    cap = assess.capacity(o, feed.spare_hours_week())
    cash = assess.cash_effect(inputs, adj, feed.flows(o))
    rk = assess.risk(o, cap, cash, ver)
    item = store.create_item(
        db,
        partner=PARTNER,
        kind=KIND,
        data=_snapshot(db, o, inputs, cash, cap, rk, ver),
        summary=f"Sent opportunity {o['id']} to Jinius with the owner's consent",
    )
    audit.record(
        db,
        actor="user",
        action="opportunity.submitted",
        entity_type="opportunity",
        entity_id=opp_id,
        summary=f"Sent to Jinius with consent ({item.ref}): {o['title']}, {eur(o['value_cents'])}",
        summary_el=f"Στάλθηκε στο Jinius με συγκατάθεση ({item.ref}): {o['title_el']}, "
        f"{eur(o['value_cents'], 'el')}",
        details={"ref": item.ref, "value_cents": o["value_cents"], "shared": item.data["consent"]["shared"],
                 "risk_grade": rk["grade"], "review": o["review"]},
    )  # fmt: skip
    db.commit()
    return await get_out(db, bank, jinius, opp_id), item


async def dismiss(db: Session, bank: BankClient, jinius: JiniusClient, opp_id: str) -> dict:
    today = get_settings().today()
    o = feed.find(today, opp_id)
    if o is None:
        raise OpportunityError(404, "No such opportunity", "Δεν βρέθηκε η ευκαιρία")
    active_connection(db)
    state = read_state(db)
    status = _status(o, state, _by_opportunity(db).get(opp_id), today)
    if status not in ("open", "declined", "needs_info", "expired"):
        raise OpportunityError(409, f"Already {status}")
    state["dismissed"].append(opp_id)
    _save_state(db, state)
    audit.record(
        db,
        actor="user",
        action="opportunity.dismissed",
        entity_type="opportunity",
        entity_id=opp_id,
        summary=f"Not now: {o['title']}",
        summary_el=f"Όχι τώρα: {o['title_el']}",
        details={"value_cents": o["value_cents"], "status_before": status},
    )
    db.commit()
    return await get_out(db, bank, jinius, opp_id)


async def confirm(db: Session, bank: BankClient, jinius: JiniusClient, opp_id: str) -> dict:
    """The owner takes an order Jinius approved: its cash flows join the forecast (audited)."""
    inputs, adj, _ = await _context(db, bank, jinius)
    o = feed.find(inputs.today, opp_id)
    if o is None:
        raise OpportunityError(404, "No such opportunity", "Δεν βρέθηκε η ευκαιρία")
    state = read_state(db)
    item = _by_opportunity(db).get(opp_id)
    status = _status(o, state, item, inputs.today)
    if status != "approved":
        raise OpportunityError(
            409, "Only an opportunity Jinius approved can be confirmed",
            "Μόνο μια ευκαιρία που ενέκρινε το Jinius μπορεί να επιβεβαιωθεί",
        )  # fmt: skip
    fl = feed.flows(o, _payment_days(item))
    cash = assess.cash_effect(inputs, adj, fl)
    rows = [
        PlanAdjustment(
            kind=ADJUSTMENT_KIND,
            ref_id=f"{opp_id}:{i}",
            on_date=date.fromisoformat(f["date"]),
            amount_cents=f["amount_cents"],
            label=f["label"],
            source="agent",
            note=f"Jinius {item.ref if item else ''}",
        )
        for i, f in enumerate(fl)
    ]
    db.add_all(rows)
    db.flush()
    state["won"][opp_id] = {
        "at": _now().isoformat(),
        "adjustment_ids": [r.id for r in rows],
        "cash": cash,
    }
    _save_state(db, state)
    if item is not None:
        item.decision = {**item.decision, "owner_confirmed_at": _now().isoformat()}
        flag_modified(item, "decision")
    audit.record(
        db,
        actor="user",
        action="opportunity.confirmed",
        entity_type="opportunity",
        entity_id=opp_id,
        summary=f"Took the order: {o['title']} ({eur(o['value_cents'])}); its cash flows are in the "
        f"forecast",
        summary_el=f"Αποδοχή παραγγελίας: {o['title_el']} ({eur(o['value_cents'], 'el')})· οι ροές "
        f"της μπήκαν στην πρόβλεψη",
        details={"ref": item.ref if item else None, "flows": fl,
                 "lowest_before_cents": cash["lowest_without_cents"],
                 "lowest_after_cents": cash["lowest_with_cents"]},
    )  # fmt: skip
    db.commit()
    return await get_out(db, bank, jinius, opp_id)


# ---- Alerts (the result back to the owner) ---------------------------------------------------------
def result_alerts(db: Session, today: date) -> list[dict[str, Any]]:
    """One alert per Jinius answer the owner hasn't acted on yet."""
    state = read_state(db)
    out = []
    for item in partner_items(db):
        oid = item.data.get("opportunity_id", "")
        if item.status not in DECISIONS or oid in state["won"] or oid in state["dismissed"]:
            continue
        opp = item.data.get("opportunity", {})
        title, title_el = opp.get("title", item.ref), opp.get("title_el", item.ref)
        head = {
            "approved": ("Jinius approved an order", "Το Jinius ενέκρινε μια παραγγελία"),
            "needs_info": ("Jinius needs more information", "Το Jinius χρειάζεται περισσότερα στοιχεία"),
            "declined": ("Jinius declined an order", "Το Jinius απέρριψε μια παραγγελία"),
        }[item.status]  # fmt: skip
        body = {
            "approved": ("Confirm it to add its cash flows to your forecast.",
                         "Επιβεβαιώστε τη για να μπουν οι ροές της στην πρόβλεψη."),
            "needs_info": (item.decision.get("reason", ""), item.decision.get("reason", "")),
            "declined": (item.decision.get("reason", ""), item.decision.get("reason", "")),
        }[item.status]  # fmt: skip
        out.append(
            {
                "id": f"opportunity:{item.ref}:{item.status}",
                "kind": "opportunity",
                "severity": "warning" if item.status == "approved" else "info",
                "title": f"{head[0]}: {title}",
                "title_el": f"{head[1]}: {title_el}",
                "body": body[0],
                "body_el": body[1],
                "date": today,
                "amount_cents": opp.get("value_cents"),
                "href": "/jinius#opportunities",
                "link_label": "Open the opportunity",
                "link_label_el": "Άνοιγμα της ευκαιρίας",
            }
        )
    return out


# ---- The partner's view (/partner/v1/jinius) -------------------------------------------------------
def partner_summary(item: PartnerItem) -> dict[str, Any]:
    opp = item.data.get("opportunity", {})
    return {
        "id": item.id,
        "ref": item.ref,
        "opportunity_id": item.data.get("opportunity_id"),
        "status": item.status,
        "kind": opp.get("kind"),
        "channel": opp.get("channel"),
        "title": opp.get("title"),
        "title_el": opp.get("title_el"),
        "buyer": opp.get("buyer", {}).get("name"),
        "business": item.data.get("business", {}).get("name"),
        "value_cents": opp.get("value_cents"),
        "risk_grade": item.data.get("risk", {}).get("grade"),
        "needs_financing": item.data.get("forecast", {}).get("needs_financing"),
        "review": item.data.get("review"),
        "submitted_at": _aware(item.created_at).isoformat(),
        "decided_at": (item.decision or {}).get("at"),
        "updated_at": _aware(item.updated_at).isoformat() if item.updated_at else None,
        "owner_confirmed": bool((item.decision or {}).get("owner_confirmed_at")),
    }


def partner_detail(item: PartnerItem) -> dict[str, Any]:
    data = copy.deepcopy(item.data)
    data.get("opportunity", {}).pop("auto_terms", None)
    return partner_summary(item) | {"submission": data, "assessment": _assessment(item)}
