"""Guided plans (docs/guided-plans.md) for the personal-side features: Pyxis tells the customer
what needs to be done, how, by whom and when, and ticks steps off by itself where it can.

- Home deposit / car (on creating the big goal): 8 steps, from the target to completion.
- Staff onboarding (on the owner's first invitations): invite, accounts opened, payroll switched.
- Checkout instalments (on a Jinius Marketplace checkout): pre-approval, order, delivery,
  instalments.

The automatic checks are read only; the plan module audits every step it ticks off.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.models import GuidedPlan, PersonalState, StaffState
from app.plans_guided import service as guided
from app.plans_guided.engine import StepAction, StepSpec


def _ctx(row: GuidedPlan) -> dict:
    return (row.data or {}).get("context") or {}


def _goal(db: Session, row: GuidedPlan) -> dict | None:
    st = db.get(PersonalState, 1)
    gid = _ctx(row).get("goal_id")
    return next((g for g in ((st.data or {}).get("goals", []) if st else []) if g["id"] == gid),
                None)  # fmt: skip


def _goal_app(db: Session, row: GuidedPlan) -> Any:
    from app.loans import service as loans

    gid = _ctx(row).get("goal_id")
    items = loans.store.list_items(db, loans.PARTNER, loans.KIND, workspace="personal")
    return next((i for i in items if i.data.get("goal_id") == gid), None)


def _ready(db: Session, row: GuidedPlan) -> bool:
    from app.routers.big_goals import big_list

    gid = _ctx(row).get("goal_id")
    g = next((x for x in big_list(db)["goals"] if x["id"] == gid), None)
    return bool(g and g["readiness"]["ready"])


def _staff(db: Session) -> list[dict]:
    st = db.get(StaffState, 1)
    return list(((st.data or {}).get("staff") or {}).values()) if st else []


def _order(db: Session, row: GuidedPlan) -> Any:
    from app.models import PartnerItem

    oid = _ctx(row).get("order_id")
    return db.get(PartnerItem, oid) if oid else None


guided.register_check("goal_standing_order", lambda db, r: bool((_goal(db, r) or {}).get(
    "standing_order")))  # fmt: skip
guided.register_check("goal_created", lambda db, r: _goal(db, r) is not None)
guided.register_check("goal_saving", lambda db, r: int((_goal(db, r) or {}).get(
    "saved_cents", 0)) > 0)  # fmt: skip
guided.register_check("goal_ready", _ready)
guided.register_check("goal_preapproved", lambda db, r: bool(
    (a := _goal_app(db, r)) and a.status in ("decided", "accepted")))  # fmt: skip
guided.register_check("staff_invited", lambda db, r: bool(_staff(db)))
guided.register_check("staff_accounts", lambda db, r: any(s.get("account") for s in _staff(db)))
guided.register_check("staff_switched", lambda db, r: any(
    s.get("payroll_switched_at") for s in _staff(db)))  # fmt: skip
guided.register_check("checkout_approved", lambda db, r: bool(_ctx(r).get(
    "application_ref")))  # fmt: skip
guided.register_check("checkout_ordered", lambda db, r: _order(db, r) is not None)
guided.register_check("checkout_delivered", lambda db, r: bool(
    (o := _order(db, r)) and o.status == "delivered"))  # fmt: skip


def home_or_car(db: Session, g: dict, today: date) -> GuidedPlan:
    big = g["big"]
    home = big["kind"] == "mortgage"
    gid = g["id"]
    ready_by = date.fromisoformat(g["target_date"])
    thing = ("home", "σπίτι") if home else ("car", "αυτοκίνητο")
    loan = ("mortgage", "στεγαστικό") if home else ("car loan", "δάνειο αυτοκινήτου")
    goals = f"/personal/goals?goal={gid}"
    steps = [
        StepSpec(id="target", who="you", due=today, done_when="goal_created",
                 title="Set the target", title_el="Ορίστε τον στόχο",
                 how=f"Done: the price and a deposit of {big['deposit_pct']}%.",
                 how_el=f"Έγινε: η τιμή και προκαταβολή {big['deposit_pct']}%.",
                 action=StepAction(label="See the plan", label_el="Το πλάνο", href=goals)),
        StepSpec(id="standing_order", who="boc", done_when="goal_standing_order",
                 title="Start the monthly standing order",
                 title_el="Ξεκινήστε τη μηνιαία πάγια εντολή",
                 how="One tap: Bank of Cyprus moves it to savings on the 1st of every month.",
                 how_el="Ένα πάτημα: η Τράπεζα Κύπρου το μεταφέρει στις αποταμιεύσεις την 1η "
                 "κάθε μήνα.",
                 action=StepAction(label="Yes, every month", label_el="Ναι, κάθε μήνα",
                                   method="POST", path=f"/personal/goals/{gid}/standing-order",
                                   body={"amount_cents": big["monthly_cents"],
                                         "frequency": "MONTHLY"})),
        StepSpec(id="check_ins", who="pyxis", done_when="goal_saving",
                 title="Monthly check-ins", title_el="Μηνιαίος έλεγχος",
                 how="Pyxis checks the pace every month and tells you if it slips.",
                 how_el="Η Pyxis ελέγχει τον ρυθμό κάθε μήνα και σας λέει αν ξεφύγει."),
        StepSpec(id="ready", who="pyxis", due=ready_by, done_when="goal_ready",
                 title="Readiness reached", title_el="Έτοιμοι για αίτηση",
                 how="The deposit is saved and the repayments fit.",
                 how_el="Η προκαταβολή μαζεύτηκε και οι δόσεις χωρούν.",
                 action=StepAction(label="Check now", label_el="Έλεγχος τώρα", method="POST",
                                   path=f"/personal/goals/{gid}/check")),
        StepSpec(id="preapproval", who="boc", done_when="goal_preapproved",
                 title=f"Get pre-approved for your {loan[0]}",
                 title_el=f"Πάρτε προέγκριση για {loan[1]}",
                 how="Pyxis sends your pack, with your savings history, after your consent.",
                 how_el="Η Pyxis στέλνει τον φάκελο, με το ιστορικό αποταμίευσης, με τη "
                 "συγκατάθεσή σας.",
                 action=StepAction(label="Get pre-approved", label_el="Προέγκριση", href=goals)),
        StepSpec(id="find", who="you", title=f"Find the {thing[0]}",
                 title_el=f"Βρείτε το {thing[1]}",
                 how="With the pre-approval you know exactly what you can spend.",
                 how_el="Με την προέγκριση ξέρετε ακριβώς πόσα μπορείτε να δώσετε."),
        StepSpec(id="final", who="boc", title="Final application", title_el="Τελική αίτηση",
                 how="Bank of Cyprus values it and confirms the loan.",
                 how_el="Η Τράπεζα Κύπρου κάνει εκτίμηση και επιβεβαιώνει το δάνειο."),
        StepSpec(id="completion", who="you", title="Completion", title_el="Ολοκλήρωση",
                 how=f"The {thing[0]} is yours.", how_el=f"Το {thing[1]} είναι δικό σας."),
    ]  # fmt: skip
    return guided.create_plan(
        db, kind=f"personal.{'home_deposit' if home else 'car'}", workspace="personal",
        title=f"Your {thing[0]}: {g['name']}", title_el=f"{g.get('name_el', g['name'])}",
        summary=f"Save the deposit, then a Bank of Cyprus {loan[0]}.",
        summary_el=f"Μαζέψτε την προκαταβολή, μετά {loan[1]} από την Τράπεζα Κύπρου.",
        steps=steps, source="big_goals", dedupe_key=f"personal:big_goal:{gid}",
        context={"goal_id": gid},
    )  # fmt: skip


def staff_onboarding(db: Session) -> GuidedPlan:
    steps = [
        StepSpec(id="invite", who="you", done_when="staff_invited",
                 title="Invite your staff to Pyxis", title_el="Προσκαλέστε το προσωπικό στην Pyxis",
                 how="A phone or email per person; send it from your phone.",
                 how_el="Ένα τηλέφωνο ή email για τον καθένα· στείλτε το από το κινητό σας.",
                 action=StepAction(label="Invite", label_el="Πρόσκληση", href="/staff")),
        StepSpec(id="accounts", who="boc", done_when="staff_accounts",
                 title="Staff open free Bank of Cyprus salary accounts",
                 title_el="Το προσωπικό ανοίγει δωρεάν λογαριασμούς μισθοδοσίας",
                 how="Each person taps their link and opens the account in a minute.",
                 how_el="Ο καθένας πατά τον σύνδεσμό του και ανοίγει τον λογαριασμό σε ένα λεπτό.",
                 action=StepAction(label="See who joined", label_el="Ποιοι μπήκαν", href="/staff")),
        StepSpec(id="payroll", who="pyxis", done_when="staff_switched",
                 title="Switch their salaries to the new accounts",
                 title_el="Οι μισθοί πάνε στους νέους λογαριασμούς",
                 how="Pyxis updates their lines in your next Bank of Cyprus payroll payment.",
                 how_el="Η Pyxis ενημερώνει τις γραμμές τους στην επόμενη πληρωμή μισθοδοσίας.",
                 action=StepAction(label="See payroll", label_el="Μισθοδοσία", href="/invoices")),
    ]  # fmt: skip
    return guided.create_plan(
        db, kind="business.staff_onboarding", workspace="business",
        title="Give your staff Pyxis free", title_el="Δωρεάν Pyxis για το προσωπικό σας",
        summary="Every small business brings its staff.",
        summary_el="Κάθε μικρή επιχείρηση φέρνει και το προσωπικό της.",
        steps=steps, source="staff", dedupe_key="business:staff_onboarding",
    )  # fmt: skip


def checkout(db: Session, order: Any, application_ref: str) -> GuidedPlan:
    d = order.data
    inst = d.get("instalments") or {}
    title = d["listing"]["title"]
    title_el = d["listing"]["title_el"]
    delivery = date.fromisoformat(d["delivery_by"])
    first = date.fromisoformat(inst["first_date"]) if inst.get("first_date") else None
    steps = [
        StepSpec(id="preapproval", who="boc", done_when="checkout_approved",
                 title="Pre-approved by Bank of Cyprus",
                 title_el="Προέγκριση από την Τράπεζα Κύπρου",
                 how="Instant, from your cash flow.", how_el="Άμεσα, από τις ταμειακές σας ροές."),
        StepSpec(id="order", who="jinius", done_when="checkout_ordered",
                 title="Order placed, shop paid in full", title_el="Η παραγγελία μπήκε, το "
                 "κατάστημα εξοφλήθηκε",
                 how="Bank of Cyprus paid the shop on Jinius upfront.",
                 how_el="Η Τράπεζα Κύπρου πλήρωσε το κατάστημα στο Jinius από πριν."),
        StepSpec(id="delivery", who="jinius", due=delivery, done_when="checkout_delivered",
                 title="Delivery", title_el="Παράδοση",
                 how="The shop updates the order on Jinius.",
                 how_el="Το κατάστημα ενημερώνει την παραγγελία στο Jinius."),
        StepSpec(id="instalments", who="boc", due=first,
                 title=f"{inst.get('count', '')} instalments, tracked in your upcoming payments",
                 title_el=f"{inst.get('count', '')} δόσεις, στις επόμενες πληρωμές σας",
                 how="Paid by direct debit from your current account.",
                 how_el="Πληρώνονται με άμεση χρέωση από τον τρεχούμενο λογαριασμό σας.",
                 action=StepAction(label="See upcoming payments", label_el="Επόμενες πληρωμές",
                                   href="/personal")),
    ]  # fmt: skip
    return guided.create_plan(
        db, kind="personal.checkout", workspace="personal",
        title=f"{title} in instalments", title_el=f"{title_el} σε δόσεις",
        steps=steps, source="checkout", dedupe_key=f"personal:checkout:{order.ref}",
        context={"order_id": order.id, "application_ref": application_ref},
    )  # fmt: skip
