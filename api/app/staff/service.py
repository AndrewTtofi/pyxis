"""Staff get Pyxis free (B2B2C): "Every small business brings its staff."

The owner already pays her staff as one Bank of Cyprus payroll payment (app/agents/banking.py).
Pyxis offers to give each of them a free personal Pyxis:

1. Consent: the owner types only a name and a phone number or email per person. Salaries, IBANs
   and anything else from the payroll are never shared.
2. Invitations: a plain EN/EL text with a personal link (`/join/<code>`), sent through WhatsApp,
   Viber or email from the owner's own phone (the web share bar). Pyxis sends nothing itself.
3. The employee opens the link (public page), joins, and is offered a free Bank of Cyprus salary
   account (figures in app/staff/incentives.py, illustrative). Opening it (demo: name, phone,
   consent; no ID numbers) switches that person's line in the owner's next payroll payment to
   the new account.

Everything is in one `staff_state` row and every step is audited.
"""

from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app import audit
from app.agents.banking import EMPLOYEES
from app.agents.text import eur
from app.config import get_settings
from app.jinius_hub.text import business
from app.models import Proposal, StaffState
from app.staff import incentives

STATE_ID = 1
# Demo: where each person's salary goes today. Two already bank with Bank of Cyprus.
DEMO_AT_BOC = {"Eleni Georgiou", "Sofia Ioannou"}
NEW_IBAN = "CY1700200128000000990000{n:04d}"  # demo Bank of Cyprus salary accounts
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s]{2,24}$")
PHONE_RE = re.compile(r"^\+?[0-9 ]{8,16}$")
CODE_RE = re.compile(r"^[a-f0-9]{8,16}$")


class StaffError(Exception):
    def __init__(self, status: int, en: str, el: str):
        super().__init__(en)
        self.status, self.en, self.el = status, en, el


def _now() -> str:
    return datetime.now(UTC).isoformat()


def roster(data: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """The staff on the payroll: names only (the IBAN and the salary stay in the payroll), plus
    anyone hired through Pyxis (`add_hire`, from the funding plan's "hire the baker" step)."""
    base = [
        {"id": f"s{i + 1}", "name": name, "bank": "boc" if name in DEMO_AT_BOC else "other"}
        for i, (name, _, _) in enumerate(EMPLOYEES)
    ]
    added = (data or {}).get("hires", [])
    return base + [{"id": h["id"], "name": h["name"], "bank": "other"} for h in added]


def hires(db: Session) -> list[dict[str, Any]]:
    """New employees added through Pyxis: id, name, gross salary, start date (for the payroll)."""
    row = db.get(StaffState, STATE_ID)
    return list(((row.data if row else None) or {}).get("hires", []))


def add_hire(
    db: Session, *, name: str, salary_cents: int, start: str, source: str
) -> dict[str, Any]:
    """Put a new employee on the payroll staff list (audited; the caller commits): they join the
    next Bank of Cyprus payroll payment from `start` and can be invited like everyone else.
    The same source (e.g. a guided plan's step) never adds twice."""
    row, data = _load(db, create=True)
    existing = data.get("hires", [])
    prev = next((h for h in existing if h.get("source") == source), None)
    if prev is not None:
        return prev
    n = len(EMPLOYEES) + len(existing) + 1
    hire = {
        "id": f"s{n}",
        "name": name,
        "salary_cents": int(salary_cents),
        "start": start,
        "iban": f"CY170020012800000012345{n:05d}",  # demo account until they open a BoC one
        "source": source,
        "added_at": _now(),
    }
    data["hires"] = [*existing, hire]
    _save(row, data)
    audit.record(
        db,
        actor="user",
        action="staff.hired",
        summary=f"Added {name} to the payroll from {start} ({eur(salary_cents)} a month)",
        summary_el=f"Προσθήκη: {name} στη μισθοδοσία από {start} "
        f"({eur(salary_cents, 'el')} τον μήνα)",
        entity_type="staff",
        entity_id=hire["id"],
        details={"salary_cents": int(salary_cents), "start": start, "source": source},
    )
    return hire


def _load(db: Session, create: bool = False) -> tuple[StaffState | None, dict[str, Any]]:
    """The state row. Reads never insert (concurrent first reads would wait on each other's
    uncommitted row); writes pass create=True."""
    row = db.get(StaffState, STATE_ID)
    if row is None and create:
        row = StaffState(id=STATE_ID, data={"consent": None, "staff": {}})
        db.add(row)
        db.flush()
    data = {"consent": None, "staff": {}, **((row.data if row else None) or {})}
    return row, data


def _save(row: StaffState | None, data: dict[str, Any]) -> None:
    assert row is not None
    row.data = dict(data)
    flag_modified(row, "data")


def web_origin() -> str:
    """Where the web app lives (the BoC redirect URI is registered on it)."""
    u = urlsplit(get_settings().boc_redirect_uri)
    return f"{u.scheme}://{u.netloc}" if u.scheme and u.netloc else ""


def payroll_paid(db: Session) -> bool:
    """True once a payroll went out as one Bank of Cyprus group payment."""
    return any(
        p.status == "executed"
        for p in db.query(Proposal).filter(Proposal.kind == "payments.payroll")
    )


def _first(name: str) -> str:
    return name.split()[0] if name else ""


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def invitation_text(person: dict, biz: dict, lang: str, link: str) -> str:
    """The message the owner sends from her own phone. Plain, short, the figures labelled."""
    bonus = incentives.WELCOME_BONUS_CENTS
    first = _first(person["name"])
    if lang == "el":
        return (
            f"Γεια σου {first}! Η επιχείρηση «{biz['name_el']}» σου δίνει δωρεάν την Pyxis, μια "
            "απλή βοηθό για τα χρήματά σου. Ο μισθός σου έρχεται μέσω της Τράπεζας Κύπρου. "
            "Μπορείς να ανοίξεις δωρεάν λογαριασμό μισθοδοσίας: χωρίς μηνιαία χρέωση τον πρώτο "
            "χρόνο, ο μισθός μπαίνει μία μέρα νωρίτερα και παίρνεις μπόνους "
            f"{eur(bonus, 'el')} με τον πρώτο μισθό (ενδεικτικά, επίδειξη). Ξεκίνα εδώ: {link}"
        )
    return (
        f"Hi {first}! {biz['name']} gives you Pyxis for free: a simple helper for your money. "
        "Your salary arrives via Bank of Cyprus. You can open a free salary account: no monthly "
        "fee for the first year, your salary lands a day earlier, and a "
        f"{eur(bonus)} welcome bonus with your first salary (illustrative, demo). Start here: "
        f"{link}"
    )


def _status(rec: dict | None, base: dict) -> str:
    if rec is None:
        return "not_invited"
    if rec.get("account"):
        return "account_opened"
    return "joined" if rec.get("joined_at") else "invited"


def _at_boc(base: dict, rec: dict | None) -> bool:
    return base["bank"] == "boc" or bool(rec and rec.get("account"))


def steps_owner(counts: dict) -> list[dict]:
    """Guided-plan steps for the owner (docs/guided-plans.md format: who, how, status)."""
    invited, opened, switched = counts["invited"], counts["accounts_opened"], counts["switched"]
    raw = [
        ("invite", "owner", invited > 0, "Invite your staff to Pyxis",
         "Προσκαλέστε το προσωπικό σας στην Pyxis",
         "Type a phone or email for each person and send the invitation from your phone.",
         "Γράψτε ένα τηλέφωνο ή email για τον καθένα και στείλτε την πρόσκληση από το κινητό σας.",
         "/staff"),
        ("accounts", "staff", opened > 0, "Your staff open free Bank of Cyprus salary accounts",
         "Το προσωπικό ανοίγει δωρεάν λογαριασμούς μισθοδοσίας στην Τράπεζα Κύπρου",
         "Each person taps the link, joins and opens the account in a minute.",
         "Ο καθένας πατά τον σύνδεσμο, μπαίνει και ανοίγει τον λογαριασμό σε ένα λεπτό.", None),
        ("payroll", "pyxis", switched > 0, "Next payroll pays them into their new accounts",
         "Η επόμενη μισθοδοσία πληρώνει στους νέους λογαριασμούς",
         "Pyxis updates each person's line in your next Bank of Cyprus payroll payment.",
         "Η Pyxis ενημερώνει τη γραμμή του καθενός στην επόμενη πληρωμή μισθοδοσίας.", "/invoices"),
    ]  # fmt: skip
    return _steps(raw)


def steps_employee(rec: dict) -> list[dict]:
    raw = [
        ("account", "you", bool(rec.get("account")), "Open your free salary account",
         "Ανοίξτε τον δωρεάν λογαριασμό μισθοδοσίας",
         "Name, phone and a tap. No ID numbers here.",
         "Όνομα, τηλέφωνο και ένα πάτημα. Χωρίς αριθμό ταυτότητας εδώ.", None),
        ("salary", "employer", False, "Your first salary lands there",
         "Ο πρώτος μισθός μπαίνει εκεί",
         "Your employer's next Bank of Cyprus payroll pays it in, a day earlier.",
         "Η επόμενη μισθοδοσία του εργοδότη σας τον πληρώνει εκεί, μία μέρα νωρίτερα.", None),
        ("goal", "you", False, "Set a savings goal", "Βάλτε έναν στόχο αποταμίευσης",
         "Pyxis puts a little aside every month for you.",
         "Η Pyxis βάζει λίγα στην άκρη κάθε μήνα για εσάς.", "/personal/goals"),
    ]  # fmt: skip
    return _steps(raw)


def _steps(raw: list[tuple]) -> list[dict]:
    out, nxt = [], False
    for key, who, done, ten, tel, hen, hel, href in raw:
        status = "done" if done else ("todo" if nxt else "next")
        nxt = nxt or not done
        out.append({"key": key, "who": who, "status": status, "title_en": ten, "title_el": tel,
                    "how_en": hen, "how_el": hel, "href": href})  # fmt: skip
    return out


def overview(db: Session) -> dict[str, Any]:
    _, data = _load(db)
    biz = business(db)
    origin = web_origin()
    people = []
    for base in roster(data):
        rec = data["staff"].get(base["id"])
        link = f"{origin}/join/{rec['code']}" if rec else None
        people.append({
            "id": base["id"],
            "name": base["name"],
            "bank": "boc" if _at_boc(base, rec) else "other",
            "status": _status(rec, base),
            "contact": rec.get("contact") if rec else None,
            "channel": rec.get("channel") if rec else None,
            "code": rec.get("code") if rec else None,
            "link": link,
            "invited_at": rec.get("invited_at") if rec else None,
            "joined_at": rec.get("joined_at") if rec else None,
            "account_opened_at": (rec.get("account") or {}).get("opened_at") if rec else None,
            "payroll_switched": bool(rec and rec.get("payroll_switched_at")),
            "text_en": invitation_text(base, biz, "en", link) if link else None,
            "text_el": invitation_text(base, biz, "el", link) if link else None,
        })  # fmt: skip
    counts = {
        "total": len(people),
        "invited": sum(p["status"] != "not_invited" for p in people),
        "joined": sum(p["status"] in ("joined", "account_opened") for p in people),
        "accounts_opened": sum(p["status"] == "account_opened" for p in people),
        "at_boc": sum(p["bank"] == "boc" for p in people),
        "switched": sum(p["payroll_switched"] for p in people),
    }
    return {
        "business": biz["name"],
        "business_el": biz["name_el"],
        "payroll_paid": payroll_paid(db),
        "consent": data["consent"],
        "people": people,
        "counts": counts,
        "package": incentives.package(),
        "owner_benefit": incentives.owner_benefit(counts["at_boc"], counts["total"]),
        "headline_en": "Every small business brings its staff.",
        "headline_el": "Κάθε μικρή επιχείρηση φέρνει και το προσωπικό της.",
        "offer_en": f"Give your {len(people)} staff Pyxis for free",
        "offer_el": f"Δώστε δωρεάν την Pyxis στους {len(people)} συνεργάτες σας",
        "shared_en": ["Each person's name", "The phone number or email you type"],
        "shared_el": ["Το όνομα του καθενός", "Το τηλέφωνο ή το email που γράφετε"],
        "not_shared_en": "Never shared: salaries, IBANs or anything else from your payroll.",
        "not_shared_el": "Δεν κοινοποιούνται ποτέ: μισθοί, IBAN ή άλλα στοιχεία της μισθοδοσίας.",
        "steps": steps_owner(counts),
        "demo": get_settings().demo_story,
    }


def invite(db: Session, people: list[dict], lang: str) -> dict[str, Any]:
    """The owner's consent tap: invitations for the people listed (name from the payroll, the
    contact the owner typed). Re-inviting someone keeps their code."""
    row, data = _load(db, create=True)
    by_id = {b["id"]: b for b in roster(data)}
    if not people:
        raise StaffError(422, "Choose at least one person", "Επιλέξτε τουλάχιστον ένα άτομο")
    clean = []
    for p in people:
        base = by_id.get(str(p.get("id")))
        if base is None:
            raise StaffError(404, "Not on the payroll", "Δεν είναι στη μισθοδοσία")
        contact = " ".join(str(p.get("contact") or "").split())
        channel = (
            "email" if EMAIL_RE.match(contact) else "phone" if PHONE_RE.match(contact) else None
        )
        if channel is None:
            raise StaffError(422, f"Add a phone number or email for {base['name']}",
                             f"Προσθέστε τηλέφωνο ή email για {base['name']}")  # fmt: skip
        clean.append((base, contact, channel))
    now = _now()
    if not data["consent"]:
        data["consent"] = {"at": now, "lang": lang, "shared": ["name", "phone_or_email"]}
        audit.record(db, actor="user", action="staff.consent",
                     summary="Consented to invite staff to Pyxis: only names and the phone or "
                     "email typed are used; no salaries or IBANs",
                     summary_el="Συγκατάθεση για πρόσκληση προσωπικού στην Pyxis: μόνο ονόματα και "
                     "το τηλέφωνο ή email που γράφτηκε· χωρίς μισθούς ή IBAN",
                     entity_type="staff", entity_id="consent",
                     details={"shared": ["name", "phone_or_email"]})  # fmt: skip
    for base, contact, channel in clean:
        rec = data["staff"].get(base["id"]) or {"code": secrets.token_hex(5)}
        rec |= {"name": base["name"], "contact": contact, "channel": channel,
                "invited_at": rec.get("invited_at") or now}  # fmt: skip
        data["staff"][base["id"]] = rec
        audit.record(db, actor="user", action="staff.invited",
                     summary=f"Invited {base['name']} to a free personal Pyxis ({channel})",
                     summary_el=f"Πρόσκληση στον/στην {base['name']} για δωρεάν προσωπική Pyxis "
                     f"({'email' if channel == 'email' else 'τηλέφωνο'})",
                     entity_type="staff", entity_id=base["id"],
                     details={"channel": channel, "code": rec["code"]})  # fmt: skip
    _save(row, data)
    db.flush()
    from app import b2c_plans  # the owner's guided plan: invite, accounts, payroll

    b2c_plans.staff_onboarding(db)
    db.commit()
    return overview(db)


def demo_joins(db: Session) -> dict[str, Any]:
    """Demo only: the invited staff join, and all but one of those at other banks open a Bank of
    Cyprus salary account (so the owner sees the counts and the fee waiver move)."""
    if not get_settings().demo_story:
        raise StaffError(403, "Only with demo data", "Μόνο με δεδομένα επίδειξης")
    row, data = _load(db, create=True)
    others = [b for b in roster(data) if b["bank"] == "other" and b["id"] in data["staff"]]
    openers = {b["id"] for b in others[:-1]} if len(others) > 1 else set()
    for base in roster(data):
        rec = data["staff"].get(base["id"])
        if rec is None:
            continue
        if not rec.get("joined_at"):
            _join(db, rec, base)
        if base["id"] in openers and not rec.get("account"):
            _open(db, rec, base, base["name"], rec.get("contact") or "")
    _save(row, data)
    db.commit()
    return overview(db)


def _find(data: dict, code: str) -> tuple[dict, dict]:
    if not CODE_RE.match(code or ""):
        raise StaffError(404, "This invitation link isn't valid", "Ο σύνδεσμος δεν ισχύει")
    for base in roster(data):
        rec = data["staff"].get(base["id"])
        if rec and rec.get("code") == code:
            return rec, base
    raise StaffError(404, "This invitation link isn't valid", "Ο σύνδεσμος δεν ισχύει")


def _join(db: Session, rec: dict, base: dict) -> None:
    rec["joined_at"] = _now()
    audit.record(db, actor=f"staff:{base['id']}", action="staff.joined",
                 summary=f"{base['name']} joined Pyxis from the invitation",
                 summary_el=f"Ο/Η {base['name']} μπήκε στην Pyxis από την πρόσκληση",
                 entity_type="staff", entity_id=base["id"])  # fmt: skip


def _open(db: Session, rec: dict, base: dict, name: str, phone: str) -> None:
    n = int(base["id"][1:])
    iban = NEW_IBAN.format(n=n)
    rec["account"] = {"opened_at": _now(), "iban": iban, "iban_masked": f"CY•• •••• {iban[-4:]}",
                      "name": name, "phone": phone, "demo": True}  # fmt: skip
    rec["payroll_switched_at"] = _now()
    audit.record(db, actor=f"staff:{base['id']}", action="staff.account.opened",
                 summary=f"{base['name']} opened a Bank of Cyprus salary account (demo)",
                 summary_el=f"Ο/Η {base['name']} άνοιξε λογαριασμό μισθοδοσίας στην Τράπεζα "
                 "Κύπρου (επίδειξη)",
                 entity_type="staff", entity_id=base["id"],
                 details={"iban_masked": rec["account"]["iban_masked"]})  # fmt: skip
    audit.record(db, actor="pyxis", action="staff.payroll.switched",
                 summary=f"Next payroll pays {base['name']} into the new Bank of Cyprus account",
                 summary_el=f"Η επόμενη μισθοδοσία πληρώνει τον/την {base['name']} στον νέο "
                 "λογαριασμό της Τράπεζας Κύπρου",
                 entity_type="staff", entity_id=base["id"],
                 details={"iban_masked": rec["account"]["iban_masked"]})  # fmt: skip


def join_view(db: Session, code: str) -> dict[str, Any]:
    """The public /join/<code> page: first name, employer, the package, the steps. No salary."""
    _, data = _load(db)
    rec, base = _find(data, code)
    biz = business(db)
    pkg = incentives.package()
    opened = bool(rec.get("account"))
    already = base["bank"] == "boc" and not opened
    first = {
        "kind": "salary_account",
        "title_en": "Open your free salary account"
        if not opened
        else "Your salary account is open",
        "title_el": "Ανοίξτε τον δωρεάν λογαριασμό μισθοδοσίας" if not opened
        else "Ο λογαριασμός μισθοδοσίας σας είναι ανοιχτός",
        "body_en": "Have your salary paid into a Bank of Cyprus account: " + "; ".join(
            _lower(i["en"]) for i in pkg["items"]) + ".",
        "body_el": "Πληρωθείτε τον μισθό σας σε λογαριασμό της Τράπεζας Κύπρου: " + "· ".join(
            _lower(i["el"]) for i in pkg["items"]) + ".",
        "done": opened or already,
    }  # fmt: skip
    return {
        "first_name": _first(base["name"]),
        "employer": biz["name"],
        "employer_el": biz["name_el"],
        "bank": "Bank of Cyprus",
        "joined": bool(rec.get("joined_at")),
        "already_at_boc": already,
        "account": {k: v for k, v in (rec.get("account") or {}).items() if k != "iban"} or None,
        "intro_en": f"Your salary arrives from {biz['name']} via Bank of Cyprus. Pyxis helps you "
        "see it, save some and never be caught short.",
        "intro_el": f"Ο μισθός σας έρχεται από την επιχείρηση «{biz['name_el']}» μέσω της "
        "Τράπεζας Κύπρου. Η "
        "Pyxis σας βοηθά να τον βλέπετε, να αποταμιεύετε και να μη σας λείψουν ποτέ χρήματα.",
        "package": pkg,
        "suggestions": [
            first,
            {
                "kind": "goal",
                "title_en": "Set a savings goal",
                "title_el": "Βάλτε έναν στόχο αποταμίευσης",
                "body_en": "A holiday, a car or a home: Pyxis saves a little every month.",
                "body_el": "Διακοπές, αυτοκίνητο ή σπίτι: η Pyxis βάζει λίγα στην άκρη κάθε μήνα.",
                "done": False,
            },
        ],  # fmt: skip
        "steps": steps_employee(rec),
    }


def join(db: Session, code: str) -> dict[str, Any]:
    row, data = _load(db, create=True)
    rec, base = _find(data, code)
    if not rec.get("joined_at"):
        _join(db, rec, base)
        _save(row, data)
        db.commit()
    return join_view(db, code)


def open_account(db: Session, code: str, name: str, phone: str) -> dict[str, Any]:
    """The mock account opening (demo): name, phone, consent; no ID numbers."""
    row, data = _load(db, create=True)
    rec, base = _find(data, code)
    if rec.get("account"):
        raise StaffError(
            409, "Your account is already open", "Ο λογαριασμός σας είναι ήδη ανοιχτός"
        )
    if not PHONE_RE.match(phone):
        raise StaffError(422, "Add a phone number", "Προσθέστε αριθμό τηλεφώνου")
    if not rec.get("joined_at"):
        _join(db, rec, base)
    _open(db, rec, base, name, phone)
    _save(row, data)
    db.commit()
    return join_view(db, code)


def payroll_switches(db: Session) -> dict[str, str]:
    """name -> new Bank of Cyprus IBAN, for the next payroll payment's lines."""
    row = db.get(StaffState, STATE_ID)
    if row is None:
        return {}
    out = {}
    for rec in (row.data or {}).get("staff", {}).values():
        acc = rec.get("account")
        if acc and rec.get("payroll_switched_at"):
            out[rec["name"]] = acc["iban"]
    return out
