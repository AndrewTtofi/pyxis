"""Big goals: a deposit for a home or a car, turned into a saving plan and a Bank of Cyprus
pre-approval when the person is ready.

- The person picks a template and sets the price (e.g. a €140,000 first flat in Latsia). Pyxis
  works out the deposit (10% for a first home: Bank of Cyprus can lend up to 90% of the price to a
  first-time buyer, indicative), a monthly saving the household can carry (what it usually keeps
  each month, after earlier goals), an optional head start from cash sitting idle in the current
  account, and the month the deposit is there.
- The monthly saving goes by Bank of Cyprus standing order (the existing B1 endpoint).
- Readiness (0-100 and a date) combines the deposit saved and the loans risk grade on the future
  repayment (income regularity, free cash, safety net, commitments; for a home the rent it
  replaces is added back). Ready = deposit saved and grade A-C.
- "Get pre-approved" runs the smart-loan flow with kind "mortgage" or "car" (the pack carries the
  goal's savings history) into the Bank of Cyprus partner queue.

All mortgage and car rules here are indicative and labelled so.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

from app.agents.text import MONTHS_EN, eur
from app.loans import engine as E
from app.personal.engine import PersonalError
from app.routers.financing import add_months, monthly_payment

ROUND = 1_000  # monthly savings in whole €10s
MIN_MONTHLY = 5_000  # €50
TEMPLATES: dict[str, dict[str, Any]] = {
    "home": {
        "key": "home", "kind": "mortgage", "icon": "home",
        "name_en": "Deposit for a first home", "name_el": "Προκαταβολή για το πρώτο σπίτι",
        "hint_en": "A flat or a house: Pyxis saves the deposit, then Bank of Cyprus lends the "
        "rest.",
        "hint_el": "Διαμέρισμα ή σπίτι: η Pyxis μαζεύει την προκαταβολή και η Τράπεζα Κύπρου "
        "δανείζει τα υπόλοιπα.",
        "price_cents": 14_000_000, "place": "Latsia", "deposit_pct": 10,
        "loan_term_months": 300, "apr": E.MORTGAGE_APR,
        "loan_en": "mortgage", "loan_el": "στεγαστικό",
    },
    "car": {
        "key": "car", "kind": "car", "icon": "car",
        "name_en": "A car", "name_el": "Ένα αυτοκίνητο",
        "hint_en": "Save a deposit, then a Bank of Cyprus car loan for the rest.",
        "hint_el": "Μαζέψτε μια προκαταβολή και μετά δάνειο αυτοκινήτου από την Τράπεζα Κύπρου.",
        "price_cents": 1_800_000, "place": "", "deposit_pct": 20,
        "loan_term_months": 60, "apr": E.CAR_APR,
        "loan_en": "car loan", "loan_el": "δάνειο αυτοκινήτου",
    },
}  # fmt: skip
SIMPLE = [
    {"key": "holiday", "icon": "plane", "name_en": "A holiday", "name_el": "Διακοπές",
     "price_cents": 150_000},
    {"key": "safety", "icon": "shield", "name_en": "A safety net", "name_el": "Ένα αποθεματικό",
     "price_cents": 300_000},
]  # fmt: skip
RULES = (
    "Indicative: for a first home Bank of Cyprus can lend up to 90% of the price, so the deposit "
    "is 10%; a car loan here assumes 20% down. Real rules, rates and terms may differ.",
    "Ενδεικτικά: για το πρώτο σπίτι η Τράπεζα Κύπρου μπορεί να δανείσει έως το 90% της τιμής, άρα "
    "η προκαταβολή είναι 10%· για το αυτοκίνητο υποθέτουμε 20% προκαταβολή. Οι πραγματικοί "
    "κανόνες, τα επιτόκια και οι όροι μπορεί να διαφέρουν.",
)


MONTHS_EL_NOM = [
    "Ιανουάριος",
    "Φεβρουάριος",
    "Μάρτιος",
    "Απρίλιος",
    "Μάιος",
    "Ιούνιος",
    "Ιούλιος",
    "Αύγουστος",
    "Σεπτέμβριος",
    "Οκτώβριος",
    "Νοέμβριος",
    "Δεκέμβριος",
]


MONTHS_EL_ACC = [
    "Ιανουάριο",
    "Φεβρουάριο",
    "Μάρτιο",
    "Απρίλιο",
    "Μάιο",
    "Ιούνιο",
    "Ιούλιο",
    "Αύγουστο",
    "Σεπτέμβριο",
    "Οκτώβριο",
    "Νοέμβριο",
    "Δεκέμβριο",
]


def month_year(d: date, lang: str) -> str:
    names = MONTHS_EL_NOM if lang == "el" else MONTHS_EN
    return f"{names[d.month - 1]} {d.year}"


def deposit_for(price: int, pct: int) -> int:
    return math.ceil(price * pct / 100 / 10_000) * 10_000  # whole €100s


def plan(price: int, tpl: dict, capacity: int, today: date, start: int = 0) -> dict:
    """Deposit, a head start (money already there), a monthly saving the household can carry,
    and the month it gets there."""
    deposit = deposit_for(price, int(tpl["deposit_pct"]))
    start = max(0, min(start, deposit))
    monthly = max(MIN_MONTHLY, min(deposit, max(0, capacity) // ROUND * ROUND))
    months = max(1, math.ceil((deposit - start) / monthly))
    return {"deposit_cents": deposit, "loan_cents": price - deposit, "start_cents": start,
            "monthly_cents": monthly, "months": months,
            "ready_by": add_months(today.replace(day=1), months + 1)}  # fmt: skip


def templates(capacity: int, today: date, idle: int = 0) -> dict:
    """`idle` is cash sitting unused in the current account: the suggested head start."""
    out = []
    for tpl in TEMPLATES.values():
        p = plan(tpl["price_cents"], tpl, capacity, today, idle)
        out.append({k: v for k, v in tpl.items() if k != "apr"} | {"apr": tpl["apr"], "example": p})
    return {"big": out, "simple": SIMPLE, "rules_en": RULES[0], "rules_el": RULES[1],
            "capacity_cents": max(0, capacity), "start_cents": max(0, idle)}  # fmt: skip


def name_for(tpl: dict, place: str, lang: str = "en") -> str:
    if tpl["key"] == "home":
        return (
            f"Home in {place}"
            if lang == "en" and place
            else (f"Σπίτι: {place}" if place else tpl[f"name_{lang}"])
        )
    return tpl[f"name_{lang}"]


def create(state: dict, today: date, template: str, price: int, place: str, capacity: int,
           monthly: int | None = None, start: int = 0) -> dict:  # fmt: skip
    tpl = TEMPLATES.get(template)
    if tpl is None:
        raise PersonalError(404, "Unknown goal template")
    if len(state["goals"]) >= 20:
        raise PersonalError(409, "You can have up to 20 goals")
    p = plan(price, tpl, capacity, today, start)
    if monthly:
        p["monthly_cents"] = monthly
        p["months"] = max(1, math.ceil((p["deposit_cents"] - p["start_cents"]) / monthly))
        p["ready_by"] = add_months(today.replace(day=1), p["months"] + 1)
    g = {
        "id": state["next_goal_id"],
        "name": name_for(tpl, place),
        "name_el": name_for(tpl, place, "el"),
        "target_cents": p["deposit_cents"],
        "saved_cents": 0,
        "target_date": p["ready_by"].isoformat(),
        "big": {"template": template, "kind": tpl["kind"], "price_cents": price,
                "deposit_pct": tpl["deposit_pct"], "loan_cents": p["loan_cents"],
                "monthly_cents": p["monthly_cents"], "place": place,
                "start_cents": p["start_cents"], "created_on": today.isoformat()},
    }  # fmt: skip
    state["next_goal_id"] += 1
    state["goals"].append(g)
    return g


def readiness(g: dict, pf: E.PersonalFacts, rent: int, today: date,
              applications: list[dict] | None = None) -> dict:  # fmt: skip
    """Readiness score (0-100), the date, one plain sentence, the factors and the steps."""
    big = g["big"]
    tpl = TEMPLATES[big["template"]]
    kind = big["kind"]
    so = g.get("standing_order") or {}
    # Plus what the goal's path freed up (app/personal/goal_path.py, a second standing order).
    extra = sum(int(o["amount_cents"]) for o in (g.get("path") or {}).get("extra_orders", []))
    pace = int(so.get("amount_cents") or big["monthly_cents"]) + extra
    target, saved = int(g["target_cents"]), int(g["saved_cents"])
    left = max(0, target - saved)
    months = math.ceil(left / pace) if left and pace else 0
    loan = int(big["loan_cents"])
    term = int(tpl["loan_term_months"])
    monthly = monthly_payment(loan, tpl["apr"], term)
    facts = E.facts_for(pf, kind, rent)
    risk = E.personal_risk(facts, loan, monthly)
    fits = risk.grade not in ("D", "E")
    ready = left == 0 and fits
    progress = min(1.0, saved / target) if target else 1.0
    score = 100 if ready else min(99, round(100 * (0.6 * progress + 0.4 * risk.score)))
    when = add_months(today.replace(day=1), months + 1) if months else today
    loan_en, loan_el = tpl["loan_en"], tpl["loan_el"]
    if ready:
        s_en = f"You're ready for a Bank of Cyprus {loan_en} pre-approval now."
        s_el = f"Μπορείτε να ζητήσετε τώρα προέγκριση για {loan_el} από την Τράπεζα Κύπρου."
    elif not fits:
        smaller = _max_price(facts, tpl, big["deposit_pct"])
        s_en = f"The {loan_en} repayments wouldn't fit yet ({risk.grade}). " + (
            f"A price up to {eur(smaller)} would."
            if smaller
            else "Paying off other debts first would help."
        )
        s_el = (f"Οι δόσεις για {loan_el} δεν χωρούν ακόμα ({risk.grade}). "
                + (f"Μια τιμή έως {eur(smaller, 'el')} θα χωρούσε." if smaller else
                   "Θα βοηθούσε να ξοφλήσετε πρώτα άλλα χρέη."))  # fmt: skip
    else:
        s_en = (
            f"Ready for a Bank of Cyprus {loan_en} pre-approval in about {months} "
            f"month{'s' if months != 1 else ''} ({month_year(when, 'en')})."
        )
        s_el = (f"Σε περίπου {months} {'μήνα' if months == 1 else 'μήνες'} "
                f"({month_year(when, 'el')}) μπορείτε να ζητήσετε προέγκριση για {loan_el} από "
                "την Τράπεζα Κύπρου.")  # fmt: skip
    pct = round(progress * 100)
    factors = [{
        "key": "pace", "status": "good" if so else "ok",
        "label_en": "Savings pace", "label_el": "Ρυθμός αποταμίευσης",
        "value_en": f"{eur(pace)} a month", "value_el": f"{eur(pace, 'el')} τον μήνα",
        "reason_en": ("Saved every month by Bank of Cyprus standing order." if so else
                      "Planned: set up the standing order so it happens by itself."),
        "reason_el": ("Αποταμιεύεται κάθε μήνα με πάγια εντολή στην Τράπεζα Κύπρου." if so else
                      "Σχέδιο: βάλτε την πάγια εντολή για να γίνεται μόνο του."),
    }] + [x.model_dump() for x in risk.factors
          if x.key in ("income", "commitments", "free_cash")]  # fmt: skip
    applied = next((a for a in (applications or []) if a.get("goal_id") == g["id"]), None)
    return {
        "goal_id": g["id"],
        "kind": kind,
        "score": score,
        "ready": ready,
        "fits": fits,
        "grade": risk.grade,
        "months_to_ready": months if fits else None,
        "ready_date": when.isoformat() if fits else None,
        "sentence_en": s_en,
        "sentence_el": s_el,
        "progress_pct": pct,
        "progress_en": f"{eur(saved)} of {eur(target)} saved ({pct}%)",
        "progress_el": f"{eur(saved, 'el')} από {eur(target, 'el')} ({pct}%)",
        "pace_cents": pace,
        "factors": factors,
        "loan": {
            "kind": kind,
            "amount_cents": loan,
            "term_months": term,
            "apr": tpl["apr"],
            "monthly_cents": monthly,
            "rent_replaced_cents": rent if kind == "mortgage" else 0,
            "price_cents": big["price_cents"],
            "deposit_pct": big["deposit_pct"],
            "label_en": RULES[0],
            "label_el": RULES[1],
        },  # fmt: skip
        "preapproval": {
            "kind": kind,
            "purpose": g["name"],
            "amount_cents": loan,
            "goal_id": g["id"],
        },  # fmt: skip
        "application": applied,
        "steps": steps(g, ready, applied),
    }


def _max_price(f: E.PersonalFacts, tpl: dict, pct: int) -> int:
    """The highest price (in €5,000 steps) whose loan grades C or better."""
    step = 500_000 if tpl["kind"] == "mortgage" else 100_000
    price = tpl["price_cents"] * 2
    while price >= step:
        loan = price - deposit_for(price, pct)
        m = monthly_payment(loan, tpl["apr"], tpl["loan_term_months"])
        if E.personal_risk(f, loan, m).grade not in ("D", "E"):
            return price
        price -= step
    return 0


def steps(g: dict, ready: bool, applied: dict | None) -> list[dict]:
    """Guided-plan steps (docs/guided-plans.md format): who does what, and what's next."""
    home = g["big"]["kind"] == "mortgage"
    so = bool(g.get("standing_order"))
    decided = bool(applied and applied.get("status") in ("decided", "accepted"))
    thing = ("home", "σπίτι") if home else ("car", "αυτοκίνητο")
    raw = [
        ("target", "you", True, "Set the target", "Ορίστε τον στόχο",
         "Done: the price and the deposit.", "Έγινε: η τιμή και η προκαταβολή.", None),
        ("standing_order", "you", so, "Start the monthly standing order",
         "Ξεκινήστε τη μηνιαία πάγια εντολή",
         "One tap: Bank of Cyprus moves it to savings every month.",
         "Ένα πάτημα: η Τράπεζα Κύπρου το μεταφέρει στις αποταμιεύσεις κάθε μήνα.", None),
        ("check_ins", "pyxis", so and g["saved_cents"] > 0, "Monthly check-ins",
         "Μηνιαίος έλεγχος", "Pyxis checks the pace every month and tells you if it slips.",
         "Η Pyxis ελέγχει τον ρυθμό κάθε μήνα και σας λέει αν ξεφύγει.", None),
        ("ready", "pyxis", ready, "Readiness reached", "Έτοιμοι για αίτηση",
         "Deposit saved and the repayments fit.", "Η προκαταβολή μαζεύτηκε και οι δόσεις χωρούν.",
         None),
        ("preapproval", "you", decided, "Get pre-approved", "Πάρτε προέγκριση",
         "Pyxis sends your pack to Bank of Cyprus after your consent.",
         "Η Pyxis στέλνει τον φάκελο στην Τράπεζα Κύπρου με τη συγκατάθεσή σας.", None),
        ("find", "you", False, f"Find the {thing[0]}", f"Βρείτε το {thing[1]}",
         "With the pre-approval you know your budget.",
         "Με την προέγκριση ξέρετε τον προϋπολογισμό σας.",
         None),
        ("final", "bank", False, "Final application", "Τελική αίτηση",
         "Bank of Cyprus values it and confirms the loan.",
         "Η Τράπεζα Κύπρου κάνει εκτίμηση και επιβεβαιώνει το δάνειο.", None),
        ("completion", "bank", False, "Completion", "Ολοκλήρωση",
         "The keys are yours.", "Τα κλειδιά είναι δικά σας.", None),
    ]  # fmt: skip
    out, waiting = [], False
    for key, who, done, ten, tel, hen, hel, href in raw:
        status = "done" if done else ("todo" if waiting else "next")
        waiting = waiting or not done
        out.append({"key": key, "who": who, "status": status, "title_en": ten, "title_el": tel,
                    "how_en": hen, "how_el": hel, "href": href})  # fmt: skip
    return out
