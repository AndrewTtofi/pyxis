"""J2: invite the suppliers Maria pays who are not on Jinius yet.

The Procurement agent looks at the open supplier bills, asks Jinius which suppliers are on the
network, and proposes an invitation (with ready-made text in English and Greek) for each one that
isn't. Nothing is sent until the owner taps "Send invitation"; then the invitation goes out through
Jinius (the mock gateway in MOCK_MODE) and the decision is audited. Invitations never touch the
forecast or the cash plan.
"""

from __future__ import annotations

from typing import Any, Literal

from sqlalchemy.orm import Session

from app import audit
from app.agents.text import eur
from app.demo.scenario import SUPPLIER_BY_ID
from app.integrations.jinius.base import JiniusClient
from app.jinius_hub import state as local
from app.jinius_hub.text import MOCK_NOTE, MOCK_NOTE_EL, business

Status = Literal["on_jinius", "proposed", "invited", "dismissed"]


class InviteError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def invitation_text(supplier: str, biz: dict[str, str]) -> tuple[str, str, str, str]:
    """(subject, body) in English, then in Greek."""
    owner = biz["owner"] or biz["name"]
    subject = f"{biz['name']} invites you to Jinius"
    body = (
        f"Hello {supplier},\n\n"
        f"{biz['name']} now sends and receives invoices on Jinius, the Bank of Cyprus business "
        f"platform. If you join, your invoices reach us the moment you send them and we can pay "
        f"them through 1bank, with the remittance advice attached, so you get paid sooner and "
        f"with less chasing.\n\n"
        f"Signing up takes a few minutes; Jinius reviews new accounts in about two business days. "
        f"The link is in this invitation from Jinius.\n\n"
        f"Thank you,\n{owner}, {biz['name']}"
    )
    subject_el = f"Η επιχείρηση {biz['name_el']} σας προσκαλεί στο Jinius"
    body_el = (
        f"Προς: {supplier}\n\nΚαλημέρα σας,\n\n"
        f"Η επιχείρηση {biz['name_el']} στέλνει και λαμβάνει πλέον τιμολόγια μέσω Jinius, της "
        f"επιχειρηματικής πλατφόρμας της Τράπεζας Κύπρου. Αν εγγραφείτε, τα τιμολόγιά σας θα "
        f"φτάνουν σε εμάς αμέσως και θα τα πληρώνουμε μέσω 1bank με συνημμένη την ανάλυση "
        f"πληρωμής, ώστε να πληρώνεστε πιο γρήγορα και χωρίς υπενθυμίσεις.\n\n"
        f"Η εγγραφή παίρνει λίγα λεπτά· το Jinius εγκρίνει τους νέους λογαριασμούς σε περίπου δύο "
        f"εργάσιμες. Ο σύνδεσμος βρίσκεται σε αυτή την πρόσκληση του Jinius.\n\n"
        f"Ευχαριστώ,\n{owner}, {biz['name_el']}"
    )
    return subject, body, subject_el, body_el


async def suppliers(db: Session, jinius: JiniusClient) -> dict[str, Any]:
    """Every supplier with an open bill, with its Jinius status and (if not on Jinius) the
    invitation the Procurement agent proposes."""
    bills = await jinius.list_bills()
    agg: dict[str, dict[str, Any]] = {}
    for b in bills:
        a = agg.setdefault(
            b.supplier_id, {"name": b.supplier_name, "bills": 0, "open_cents": 0, "what": []}
        )
        a["bills"] += 1
        a["open_cents"] += b.amount_cents
        if b.description not in a["what"]:
            a["what"].append(b.description)
    members = {m.supplier_id: m for m in await jinius.network_status(list(agg))}
    dismissed = set(local.read(db)["dismissed"])
    biz = business(db)
    items = []
    for sid, a in agg.items():
        m = members.get(sid)
        if m is None:
            continue  # Jinius couldn't tell (no account connected)
        status: Status = (
            "on_jinius"
            if m.on_jinius
            else "invited"
            if m.invited
            else "dismissed"
            if sid in dismissed
            else "proposed"
        )
        known = SUPPLIER_BY_ID.get(sid)
        item: dict[str, Any] = {
            "supplier_id": sid,
            "name": a["name"],
            "email": known.email if known else "",
            "status": status,
            "bills": a["bills"],
            "open_cents": a["open_cents"],
            "invited_at": m.invited_at.isoformat() if m.invited_at else None,
        }
        if not m.on_jinius:
            subject, body, subject_el, body_el = invitation_text(a["name"], biz)
            open_en, open_el = eur(a["open_cents"]), eur(a["open_cents"], "el")
            item |= {
                "title": f"Invite {a['name']} to Jinius",
                "title_el": f"Πρόσκληση της {a['name']} στο Jinius",
                "rationale": (
                    f"You have {open_en} of open bills from {a['name']}, and their invoices "
                    f"still arrive outside Jinius. On Jinius they arrive as e-invoices you pay "
                    f"in one tap."
                ),
                "rationale_el": (
                    f"Έχετε ανοιχτούς λογαριασμούς {open_el} από την {a['name']} και τα τιμολόγιά "
                    f"της έρχονται ακόμα εκτός Jinius. Στο Jinius θα έρχονται ως ηλεκτρονικά "
                    f"τιμολόγια που πληρώνετε με ένα πάτημα."
                ),
                "subject": subject,
                "subject_el": subject_el,
                "message": body,
                "message_el": body_el,
            }
        items.append(item)
    order = {"proposed": 0, "invited": 1, "dismissed": 2, "on_jinius": 3}
    items.sort(key=lambda i: (order[i["status"]], -i["open_cents"], i["name"]))
    return {
        "items": items,
        "to_invite": sum(1 for i in items if i["status"] == "proposed"),
        "invited": sum(1 for i in items if i["status"] == "invited"),
        "on_jinius": sum(1 for i in items if i["status"] == "on_jinius"),
        "source_note": MOCK_NOTE,
        "source_note_el": MOCK_NOTE_EL,
    }


async def _find(db: Session, jinius: JiniusClient, supplier_id: str) -> dict[str, Any]:
    for i in (await suppliers(db, jinius))["items"]:
        if i["supplier_id"] == supplier_id:
            return i
    raise InviteError(404, "No such supplier")


async def invite(db: Session, jinius: JiniusClient, supplier_id: str) -> dict[str, Any]:
    """Send the proposed invitation through Jinius (after the owner's tap), audited."""
    item = await _find(db, jinius, supplier_id)
    if item["status"] not in ("proposed", "dismissed"):
        raise InviteError(409, f"Already {item['status'].replace('_', ' ')}")
    inv = await jinius.invite_supplier(supplier_id, item["name"], item["email"], item["message"])
    st = local.read(db)
    st["dismissed"] = [s for s in st["dismissed"] if s != supplier_id]
    local.save(db, st)
    audit.record(
        db,
        actor="user",
        action="jinius.invite",
        entity_type="jinius_supplier",
        entity_id=supplier_id,
        summary=f"Invited {item['name']} to Jinius",
        summary_el=f"Πρόσκληση της {item['name']} στο Jinius",
        details={
            "channel": "jinius",
            "proposed_by": "agent:procurement",
            "invitation_id": inv.invitation_id,
            "email": inv.email,
            "mock": True,
        },
    )
    db.commit()
    return item | {
        "status": "invited",
        "invited_at": inv.sent_at.isoformat(),
        "result": f"Invitation sent to {item['name']} through Jinius.",
        "result_el": f"Η πρόσκληση στάλθηκε στην {item['name']} μέσω Jinius.",
    }


async def dismiss(db: Session, jinius: JiniusClient, supplier_id: str) -> dict[str, Any]:
    item = await _find(db, jinius, supplier_id)
    if item["status"] != "proposed":
        raise InviteError(409, f"Already {item['status'].replace('_', ' ')}")
    st = local.read(db)
    st["dismissed"] = sorted({*st["dismissed"], supplier_id})
    local.save(db, st)
    audit.record(
        db,
        actor="user",
        action="jinius.invite.dismiss",
        entity_type="jinius_supplier",
        entity_id=supplier_id,
        summary=f"Dismissed: invite {item['name']} to Jinius",
        summary_el=f"Απορρίφθηκε: πρόσκληση της {item['name']} στο Jinius",
    )
    db.commit()
    return item | {"status": "dismissed"}
