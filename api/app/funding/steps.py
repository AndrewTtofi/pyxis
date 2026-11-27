# ruff: noqa: E501  (bilingual prose templates)
"""The guided plan Pyxis makes when the owner accepts "finance it and keep your cash to hire"
(docs/guided-plans.md). Built from the comparison, so every date and amount is the engine's."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.text import MONTHS_EL, MONTHS_EN, eur
from app.funding.engine import Comparison, in_month
from app.growth.plan import OVEN_SERVICE_SUPPLIER
from app.models import BusinessProfile, GuidedPlan
from app.plans_guided import service as guided
from app.plans_guided.engine import StepAction, StepSpec
from app.routers.financing import add_months

KIND = "funding.finance_and_hire"


def _day(d: date, lang: str) -> str:
    return (
        f"{d.day} {MONTHS_EL[d.month - 1]}" if lang == "el" else f"{d.day} {MONTHS_EN[d.month - 1]}"
    )


def business_name(db: Session) -> str:
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    return (row.name if row and row.name else "") or "Our bakery"


def job_ad(c: Comparison, name: str) -> tuple[str, str]:
    h = c.hire
    assert h is not None
    start_en = in_month(h.start, "en") if h.start else "soon"
    start_el = in_month(h.start, "el") if h.start else "σύντομα"
    salary_en, salary_el = eur(h.cost.salary_month_cents), eur(h.cost.salary_month_cents, "el")
    en = (
        f"{name} in Nicosia is hiring a baker, full time, starting {start_en}. Early mornings, "
        f"busiest on Fridays and Saturdays, a new deck oven. {salary_en} a month gross plus the 13th "
        f"salary, social insurance and paid leave; salary paid into a Bank of Cyprus account. "
        f"Experience with bread and pastries welcome; we train. Call or message us to apply."
    )
    el = (
        f"Η {name} στη Λευκωσία ζητά αρτοποιό, πλήρους απασχόλησης, από {start_el.removeprefix('τον ')}. "
        f"Πρωινή βάρδια, περισσότερη δουλειά Παρασκευή και Σάββατο, καινούργιος φούρνος. "
        f"{salary_el} τον μήνα μικτά, συν 13ο μισθό, κοινωνικές ασφαλίσεις και άδεια μετ' αποδοχών· "
        f"ο μισθός πληρώνεται σε λογαριασμό της Τράπεζας Κύπρου. Εμπειρία σε ψωμί και αρτοσκευάσματα "
        f"ευπρόσδεκτη· εκπαιδεύουμε. Τηλεφωνήστε ή στείλτε μας μήνυμα."
    )
    return en, el


def steps_for(db: Session, c: Comparison, today: date) -> list[StepSpec]:
    p = c.purchase
    on = date.fromisoformat(p["date"])
    oven = p["key"] == "oven"
    what, what_el = (
        (p["label"].lower(), p["label_el"].lower()) if not oven else ("the oven", "τον φούρνο")
    )
    lt = c.loan_terms
    steps = [
        StepSpec(
            id="preapprove",
            who="you",
            due=today,
            title="Get pre-approved by Bank of Cyprus",
            title_el="Προέγκριση από την Τράπεζα Κύπρου",
            how=f"Open the loan screen ({eur(lt.amount_cents)} for {what} is filled in), check what is shared and tap Send. Nothing goes to the bank before you consent.",
            how_el=f"Ανοίξτε την οθόνη του δανείου ({eur(lt.amount_cents, 'el')} για {what_el}, ήδη συμπληρωμένο), δείτε τι κοινοποιείται και πατήστε Αποστολή. Τίποτα δεν πηγαίνει στην τράπεζα πριν συναινέσετε.",
            action=StepAction(
                label="Get pre-approved", label_el="Προέγκριση", href=c.pre_approve_href
            ),
            done_when="loan_applied",
        ),
        StepSpec(
            id="accept",
            who="boc",
            due=today + timedelta(days=3),
            title="Accept the bank's offer",
            title_el="Αποδεχτείτε την προσφορά της τράπεζας",
            how=f"Bank of Cyprus answers in a few days. Accept the offer on the Loans page: {eur(lt.monthly_cents)} a month from {_day(lt.first_payment, 'en')}, and the money arrives for the purchase.",
            how_el=f"Η Τράπεζα Κύπρου απαντά σε λίγες μέρες. Αποδεχτείτε την προσφορά στη σελίδα Δάνεια: {eur(lt.monthly_cents, 'el')} τον μήνα από τις {_day(lt.first_payment, 'el')}, και τα χρήματα έρχονται για την αγορά.",
            action=StepAction(label="Open my loan", label_el="Το δάνειό μου", href="/loans"),
            done_when="loan_accepted",
        ),
    ]
    if oven:
        steps += [
            StepSpec(
                id="order",
                who="jinius",
                due=today + timedelta(days=5),
                title="Order the oven on Jinius",
                title_el="Παραγγείλτε τον φούρνο στο Jinius",
                how=f"On Inventory, order the deck oven through Jinius for delivery by {_day(on, 'en')}. Pay the supplier from the loan when it arrives.",
                how_el=f"Στο Απόθεμα, παραγγείλτε τον φούρνο μέσω Jinius για παράδοση ως τις {_day(on, 'el')}. Πληρώστε τον προμηθευτή από το δάνειο όταν φτάσει.",
                action=StepAction(
                    label="Order on Jinius", label_el="Παραγγελία στο Jinius", href="/inventory"
                ),
            ),
            StepSpec(
                id="install",
                who="you",
                due=on,
                title=f"Book the installation and stop the old oven's service with {OVEN_SERVICE_SUPPLIER}",
                title_el=f"Κλείστε την εγκατάσταση και σταματήστε το σέρβις του παλιού φούρνου με την {OVEN_SERVICE_SUPPLIER}",
                how=f"Agree the installation day with the supplier ({_day(on, 'en')}). Then tell {OVEN_SERVICE_SUPPLIER} the quarterly service ends: the new oven's warranty covers it.",
                how_el=f"Συμφωνήστε τη μέρα εγκατάστασης με τον προμηθευτή ({_day(on, 'el')}). Μετά ενημερώστε την {OVEN_SERVICE_SUPPLIER} ότι το τριμηνιαίο σέρβις σταματά: το καλύπτει η εγγύηση του νέου φούρνου.",
            ),
        ]
    else:
        steps.append(StepSpec(
            id="buy", who="you", due=on,
            title=f"Buy {what}", title_el=f"Αγοράστε {what_el}",
            how=f"Pay the seller from the loan on {_day(on, 'en')}; keep the invoice for your accountant.",
            how_el=f"Πληρώστε τον πωλητή από το δάνειο στις {_day(on, 'el')}· κρατήστε το τιμολόγιο για τον λογιστή σας.",
        ))  # fmt: skip
    h = c.hire
    hire_on = h.start if h and h.start and h.pays_for_itself else None
    if hire_on:
        ad_en, ad_el = job_ad(c, business_name(db))
        steps += [
            StepSpec(
                id="job_ad",
                who="pyxis",
                due=max(today, hire_on - timedelta(days=28)),
                title="Post the job ad",
                title_el="Δημοσιεύστε την αγγελία",
                how="Pyxis wrote it in English and Greek. Copy it and share it on Facebook, ergodotisi.com or with your customers.",
                how_el="Η Pyxis την έγραψε στα Ελληνικά και στα Αγγλικά. Αντιγράψτε την και μοιραστείτε την στο Facebook, στο ergodotisi.com ή με τους πελάτες σας.",
                draft=ad_en,
                draft_el=ad_el,
            ),
            StepSpec(
                id="payroll",
                who="you",
                due=hire_on,
                title="Hire and add the baker to your Bank of Cyprus payroll",
                title_el="Προσλάβετε και προσθέστε τον αρτοποιό στη μισθοδοσία της Τράπεζας Κύπρου",
                how=f"Register him with Social Insurance on his first day. From then on his {eur(h.cost.salary_month_cents)} goes in the same payroll payment as the team: {eur(h.payroll_after_cents)} a month instead of {eur(h.payroll_now_cents)}.",
                how_el=f"Δηλώστε τον στις Κοινωνικές Ασφαλίσεις από την πρώτη μέρα. Από τότε τα {eur(h.cost.salary_month_cents, 'el')} του μπαίνουν στην ίδια πληρωμή μισθοδοσίας με την ομάδα: {eur(h.payroll_after_cents, 'el')} τον μήνα αντί για {eur(h.payroll_now_cents, 'el')}.",
                action=StepAction(label="Open payroll", label_el="Μισθοδοσία", href=h.payroll_href),
                on_done="funding_hire",  # the new baker joins the payroll staff list
            ),
        ]
        if h.staff_invite_href:
            steps.append(StepSpec(
                id="invite", who="you", due=hire_on,
                title="Invite him to Pyxis and a free Bank of Cyprus salary account",
                title_el="Προσκαλέστε τον στην Pyxis και σε δωρεάν λογαριασμό μισθοδοσίας της Τράπεζας Κύπρου",
                how="Your staff get Pyxis free. Send the invitation; he opens a salary account at no cost and is paid on the day.",
                how_el="Το προσωπικό σας έχει την Pyxis δωρεάν. Στείλτε την πρόσκληση· ανοίγει λογαριασμό μισθοδοσίας χωρίς κόστος και πληρώνεται την ίδια μέρα.",
                action=StepAction(label="Invite", label_el="Πρόσκληση", href=h.staff_invite_href),
            ))  # fmt: skip
    check = add_months(hire_on or on, 1)
    steps.append(StepSpec(
        id="check_in", who="pyxis", due=check,
        title="Check in after the first month: did sales go up?",
        title_el="Έλεγχος μετά τον πρώτο μήνα: ανέβηκαν οι πωλήσεις;",
        how=f"On {_day(check, 'en')} Pyxis compares your real card sales with the plan and tells you if it's on track.",
        how_el=f"Στις {_day(check, 'el')} η Pyxis συγκρίνει τις πραγματικές πωλήσεις με κάρτα με το πλάνο και σας λέει αν πάει καλά.",
        action=StepAction(label="See the check-in", label_el="Ο έλεγχος", href="/funding?view=check-in"),
    ))  # fmt: skip
    # Steps unlock in order, so they go in date order (the job ad goes out while the oven ships).
    return sorted(steps, key=lambda s: s.due or today)


def create(db: Session, c: Comparison, today: date) -> GuidedPlan:
    p = c.purchase
    oven = p["key"] == "oven"
    hire = c.hire and c.hire.start and c.hire.pays_for_itself
    title = (
        ("Finance the oven and hire a baker" if oven else f"Finance the {p['label'].lower()}")
        if hire
        else ("Finance the oven" if oven else f"Finance the {p['label'].lower()}")
    )
    title_el = (
        (
            "Δάνειο για τον φούρνο και πρόσληψη αρτοποιού"
            if oven
            else f"Δάνειο για {p['label_el'].lower()}"
        )
        if hire
        else ("Δάνειο για τον φούρνο" if oven else f"Δάνειο για {p['label_el'].lower()}")
    )
    return guided.create_plan(
        db, kind=KIND, workspace="business", title=title, title_el=title_el,
        summary=c.headline, summary_el=c.headline_el, source="funding",
        dedupe_key=f"funding:{p['key']}:{p['amount_cents']}",
        context={"purchase": p, "loan_amount_cents": c.loan_terms.amount_cents,
                 "monthly_cents": c.loan_terms.monthly_cents, "net_vs_cash_cents": c.net_vs_cash_cents,
                 "hire_start": c.hire.start.isoformat() if hire and c.hire and c.hire.start else None,
                 "gains_month_cents": c.hire.gain_month_cents if c.hire else 0,
                 "salary_cents": c.hire.cost.salary_month_cents if c.hire else None},
        steps=steps_for(db, c, today), actor="agent:funding",
    )  # fmt: skip


# --- Automatic steps: the loan application and the bank's offer -----------------------------
def _loan_items(db: Session, row: GuidedPlan):
    from app.loans import service as loans
    from app.partner import store

    amount = int((row.data or {}).get("context", {}).get("loan_amount_cents") or 0)
    return [i for i in store.list_items(db, loans.PARTNER, loans.KIND, workspace="business")
            if int(i.data.get("amount_cents") or 0) == amount and i.created_at >= row.created_at]  # fmt: skip


def _applied(db: Session, row: GuidedPlan) -> bool:
    return bool(_loan_items(db, row))


def _accepted(db: Session, row: GuidedPlan) -> bool:
    from app.loans import service as loans

    return any(i.status == loans.ACCEPTED for i in _loan_items(db, row))


def _hired(db: Session, row: GuidedPlan, step) -> None:
    """Step "hire and add the baker to the payroll" done: the new baker joins the payroll staff list
    (the next BoC payroll payment and the staff invitations, app/staff)."""
    from app.staff import service as staff

    ctx = (row.data or {}).get("context", {})
    if not ctx.get("salary_cents") or not ctx.get("hire_start"):
        return
    staff.add_hire(db, name="New baker (Νέος αρτοποιός)", salary_cents=int(ctx["salary_cents"]),
                   start=str(ctx["hire_start"]), source=f"guided_plan:{row.id}:{step.id}")  # fmt: skip


guided.register_on_done("funding_hire", _hired)
guided.register_check("loan_applied", _applied)
guided.register_check("loan_accepted", _accepted)
