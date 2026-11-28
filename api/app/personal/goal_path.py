"""The path to a goal: a short, numbered route from "I want this" to "it's mine", with the help of
Bank of Cyprus and Jinius. Pure functions, no database (the router gathers the inputs).

For any goal (a simple one like a holiday or a laptop, or a big one like a home or a car) the path
answers, with the person's own numbers:

- how much is left and by when; the monthly saving it needs and whether it fits in what the
  household usually keeps (after its other goals);
- the date it's reached without the path (the planned monthly saving only) and with it (plus the
  money the cuts free up);
- four steps, each with who helps (you / Pyxis / Bank of Cyprus / Jinius), what that partner brings,
  whether it's done and one main button:
    1. save: a Bank of Cyprus standing order into savings
       (B1, `POST /personal/goals/{id}/standing-order`)
    2. free up: Pyxis's cuts (subscriptions, budgets, round-ups) and Jinius cheaper same-quality
       deals, then a second standing order moves the freed money to the goal
       (`POST /personal/goals/{id}/path/free-up`)
    3. Jinius: buy it (or furnish the new home) on Jinius Marketplace in instalments, or for a car
       insure it for less through Jinius
    4. Bank of Cyprus: the mortgage / car-loan pre-approval (big goals) or, only if it's needed
       sooner, a personal loan, with what it costs a month (indicative).

Dates: a standing order starts on the 1st of next month, so n monthly payments end in month n.
A big goal is "ready to ask the bank" the month after (the same rule as app/personal/big_goals.py),
so the demo home (€140,000, 10% deposit) still reads about 28 months.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

from app.agents.text import day, eur
from app.personal.big_goals import MONTHS_EL_ACC, month_year
from app.plans_guided.engine import WHO_WORDS
from app.routers.financing import PERSONAL_LOAN_APR, add_months, monthly_payment

MIN_ORDER_CENTS = 1_000  # the standing-order endpoint takes €10 or more
ROUND = 100  # monthly amounts in whole euros
# Suggestions (app/personal/engine.py) that lower monthly spending. A one-off move of idle cash
# is not a monthly saving, so it isn't one of the cuts.
MONTHLY_KINDS = ("cancel_subscription", "switch_plan", "budget", "round_up")
# What each partner brings, said once per step.
BRINGS = {
    "save": (
        "Bank of Cyprus: a savings pocket at no cost and a standing order that moves the money by "
        "itself, so you never have to remember.",
        "Τράπεζα Κύπρου: αποταμιευτικός λογαριασμός χωρίς κόστος και πάγια εντολή που μεταφέρει τα "
        "χρήματα μόνη της, χωρίς να χρειάζεται να το θυμάστε.",
    ),
    "free_up": (
        "Pyxis finds what you pay for and don't use; Jinius finds the same quality for less from "
        "Cypriot sellers. Bank of Cyprus moves what you free up to this goal.",
        "Η Pyxis βρίσκει ό,τι πληρώνετε χωρίς να το χρησιμοποιείτε· το Jinius βρίσκει την ίδια "
        "ποιότητα φθηνότερα από Κύπριους πωλητές. Η Τράπεζα Κύπρου μεταφέρει όσα περισσεύουν σε "
        "αυτόν τον στόχο.",
    ),
    "jinius_buy": (
        "Jinius Marketplace: Cypriot shops, delivered. Bank of Cyprus pays the shop in full and "
        "you pay in instalments, only if they fit.",
        "Jinius Marketplace: κυπριακά καταστήματα, με παράδοση. Η Τράπεζα Κύπρου πληρώνει όλο το "
        "ποσό στο κατάστημα και εσείς πληρώνετε σε δόσεις, μόνο αν χωρούν.",
    ),
    "jinius_deal": (
        "Jinius: the same cover for less, through Jinius Tenders. You only ask for prices; nothing "
        "changes until you say yes.",
        "Jinius: την ίδια κάλυψη φθηνότερα, μέσω Jinius Tenders. Απλώς ζητάτε τιμές· τίποτα δεν "
        "αλλάζει αν δεν πείτε ναι.",
    ),
    "boc_big": (
        "Bank of Cyprus: a pre-approval from your own numbers and savings history, so you know "
        "your budget before you look.",
        "Τράπεζα Κύπρου: προέγκριση με βάση τα δικά σας νούμερα και το ιστορικό αποταμίευσης, ώστε "
        "να ξέρετε τον προϋπολογισμό σας πριν ψάξετε.",
    ),
    "boc_loan": (
        "Bank of Cyprus: a smart personal loan with an answer in minutes, only if the repayments "
        "fit. Saving costs nothing; borrowing costs interest.",
        "Τράπεζα Κύπρου: έξυπνο προσωπικό δάνειο με απάντηση σε λίγα λεπτά, μόνο αν οι δόσεις "
        "χωρούν. Η αποταμίευση δεν κοστίζει· ο δανεισμός κοστίζει τόκους.",
    ),
}
INDICATIVE = (
    "Indicative rates and terms; Bank of Cyprus confirms the real ones.",
    "Ενδεικτικά επιτόκια και όροι· η Τράπεζα Κύπρου επιβεβαιώνει τους πραγματικούς.",
)
# A big goal's Jinius step: what you'll need once it's yours.
BIG_JINIUS = {"mortgage": "sofa", "car": None}


def months_to(left: int, pace: int) -> int | None:
    """Monthly payments needed to cover `left` at `pace` (None if it never gets there)."""
    if left <= 0:
        return 0
    if pace <= 0:
        return None
    return math.ceil(left / pace)


def reach_date(today: date, months: int | None, big: bool) -> date | None:
    """The month it's reached: n payments from the 1st of next month end in month n; a big goal is
    ready for the bank the month after (as in app/personal/big_goals.py)."""
    if months is None:
        return None
    if months == 0:
        return today
    return add_months(today.replace(day=1), months + (1 if big else 0))


def _my(d: date | None, lang: str) -> str:
    if d is None:
        return "never" if lang == "en" else "ποτέ"
    if lang == "el":  # after "τον": the accusative ("τον Απρίλιο 2029")
        return f"{MONTHS_EL_ACC[d.month - 1]} {d.year}"
    return month_year(d, lang)


def _n_months(n: int, lang: str) -> str:
    if lang == "el":
        return f"{n} {'μήνα' if n == 1 else 'μήνες'}"
    return f"{n} month{'s' if n != 1 else ''}"


def _pct_el(apr: float) -> str:
    return f"{apr * 100:.1f}".replace(".", ",")


def loan_term(cents: int) -> int:
    """A sensible personal-loan term for this amount (indicative)."""
    return 12 if cents <= 300_000 else 24 if cents <= 1_000_000 else 36


def cut_monthly(yearly_cents: int) -> int:
    return round(yearly_cents / 12)


def cuts_from(
    suggestions: list[dict], decided: dict[str, dict], offers: list[dict], skip_categories=()
) -> list[dict]:
    """Every monthly cut Pyxis and Jinius know about, open or already taken.

    `suggestions`: app/personal/engine.py suggestions (proposed ones are open). `decided`: the
    state's decisions (approved ones are taken). `offers`: the personal Jinius cheaper-deal items
    (app/offers/engine.py savings; "open" or "switched")."""
    out: list[dict] = []
    seen: set[str] = set()
    for s in suggestions:
        if s.get("kind") not in MONTHLY_KINDS or s["id"] in seen:
            continue
        status = s.get("status", "proposed")
        if status == "dismissed":
            continue
        seen.add(s["id"])
        out.append(
            {
                "id": s["id"],
                "source": "pyxis",
                "title": s["title"],
                "title_el": s["title_el"],
                "monthly_cents": cut_monthly(int(s["yearly_saving_cents"])),
                "status": "open" if status == "proposed" else "taken",
            }
        )
    for sid, s in decided.items():
        if sid in seen or s.get("kind") not in MONTHLY_KINDS or s.get("status") != "approved":
            continue
        out.append(
            {
                "id": sid,
                "source": "pyxis",
                "title": s["title"],
                "title_el": s["title_el"],
                "monthly_cents": cut_monthly(int(s["yearly_saving_cents"])),
                "status": "taken",
            }
        )
    for o in offers:
        if o["status"] not in ("open", "switched") or o.get("category") in skip_categories:
            continue
        out.append(
            {
                "id": o["id"],
                "source": "jinius",
                "title": o["title"],
                "title_el": o["title_el"],
                "monthly_cents": cut_monthly(int(o["saving_year_cents"])),
                "status": "open" if o["status"] == "open" else "taken",
            }
        )
    out = [c for c in out if c["monthly_cents"] > 0]
    out.sort(key=lambda c: (c["status"] != "open", -c["monthly_cents"], c["id"]))
    return out


def extra_cents(g: dict) -> int:
    """What the goal's free-up standing orders add each month."""
    return sum(int(o["amount_cents"]) for o in (g.get("path") or {}).get("extra_orders", []))


def planned_monthly(g: dict, capacity: int) -> int:
    """The base monthly saving: the standing order if there is one, else the plan (big goals) or
    what reaches the date, capped by what fits (simple goals)."""
    so = g.get("standing_order") or {}
    if so.get("amount_cents"):
        return int(so["amount_cents"])
    if g.get("big"):
        return int(g["big"]["monthly_cents"])
    need = int(g["monthly_needed_cents"])
    fit = max(0, capacity) // ROUND * ROUND
    return max(MIN_ORDER_CENTS, min(need, fit) if fit else need)


def compute(
    g: dict,
    *,
    today: date,
    capacity: int,
    cuts: list[dict],
    assigned_elsewhere: int,
    jinius: dict | None,
    loan: dict,
) -> dict[str, Any]:
    """The path for goal `g` (an engine.goals row, with `big` for a home or a car).

    `capacity`: what the household usually keeps a month after its other goals.
    `cuts`: from `cuts_from`. `assigned_elsewhere`: taken cuts already sent to other goals.
    `jinius`: {"mode": "buy"|"deal", ...} or None. `loan`: the Bank of Cyprus step's figures."""
    big = bool(g.get("big"))
    target, saved = int(g["target_cents"]), int(g["saved_cents"])
    left = max(0, target - saved)
    so = g.get("standing_order")
    extra = extra_cents(g)
    base = planned_monthly(g, capacity)
    need = base if big else int(g["monthly_needed_cents"])

    open_cents = sum(c["monthly_cents"] for c in cuts if c["status"] == "open")
    taken = sum(c["monthly_cents"] for c in cuts if c["status"] == "taken")
    unassigned = max(0, taken - assigned_elsewhere - extra)
    if unassigned < MIN_ORDER_CENTS:
        unassigned = 0  # rounding left-overs and tiny cuts aren't worth a standing order
    # What step 2 can still add to this goal, in whole euros (the standing order it sets up).
    to_free = (open_cents + unassigned) // ROUND * ROUND
    freed_total = extra + to_free

    without_m = months_to(left, base)
    with_m = months_to(left, base + freed_total)
    without = reach_date(today, without_m, big)
    with_ = reach_date(today, with_m, big)
    sooner = (without_m - with_m) if without_m is not None and with_m is not None else None
    by = date.fromisoformat(g["target_date"])

    fits = need <= capacity
    fits_with = need <= capacity + freed_total
    if left == 0:
        aff = ("You've saved it all.", "Τα μαζέψατε όλα.")
    elif fits:
        aff = (
            f"{eur(need)} a month fits: you usually keep about {eur(capacity)} a month after "
            "your other goals.",
            f"Τα {eur(need, 'el')} τον μήνα χωρούν: συνήθως σας μένουν περίπου "
            f"{eur(capacity, 'el')} τον μήνα μετά τους άλλους στόχους σας.",
        )
    elif fits_with:
        aff = (
            f"{eur(need)} a month is more than the {eur(capacity)} you usually keep, but step 2 "
            f"frees up {eur(freed_total)} and then it fits.",
            f"Τα {eur(need, 'el')} τον μήνα είναι περισσότερα από τα {eur(capacity, 'el')} που "
            f"συνήθως σας μένουν, αλλά το βήμα 2 ελευθερώνει {eur(freed_total, 'el')} και τότε "
            "χωρούν.",
        )
    else:
        aff = (
            f"{eur(need)} a month is more than you can put aside today (about "
            f"{eur(capacity + freed_total)} after your other goals, with the cuts). Free up "
            "more, move the date or lower the amount.",
            f"Τα {eur(need, 'el')} τον μήνα είναι περισσότερα από όσα μπορείτε να βάλετε στην "
            f"άκρη σήμερα (περίπου {eur(capacity + freed_total, 'el')} μετά τους άλλους στόχους, "
            "με τις περικοπές). Ελευθερώστε κι άλλα, αλλάξτε την ημερομηνία ή μειώστε το "
            "ποσό.",
        )

    what = ("the deposit", "την προκαταβολή") if big else ("it", "")
    if left == 0:
        head = (
            f"You have the {eur(target)}. Next: the steps below.",
            f"Έχετε τα {eur(target, 'el')}. Επόμενο: τα παρακάτω βήματα.",
        )
    elif sooner:
        head = (
            f"{eur(left)} to go. At {eur(base)} a month you reach {what[0]} in "
            f"{_my(without, 'en')}; with these steps in {_my(with_, 'en')}, "
            f"{_n_months(sooner, 'en')} sooner.",
            f"Μένουν {eur(left, 'el')}. Με {eur(base, 'el')} τον μήνα φτάνετε τον "
            f"{_my(without, 'el')}· με αυτά τα βήματα τον {_my(with_, 'el')}, "
            f"{_n_months(sooner, 'el')} νωρίτερα.",
        )
    else:
        head = (
            f"{eur(left)} to go. At {eur(base + extra)} a month you reach {what[0]} in "
            f"{_my(with_, 'en')}.",
            f"Μένουν {eur(left, 'el')}. Με {eur(base + extra, 'el')} τον μήνα φτάνετε τον "
            f"{_my(with_, 'el')}.",
        )

    steps = [
        _step_save(g, base, so),
        _step_free_up(g, cuts, to_free, extra, left, base, today, big),
        *([_step_jinius(jinius)] if jinius else []),
        _step_boc(g, loan),
    ]
    required = [s for s in steps if not s["optional"]]
    first = next((s for s in steps if s["status"] != "done" and not s["optional"]), None)
    first = first or next((s for s in steps if s["status"] != "done"), None)
    for i, s in enumerate(steps, start=1):
        s["n"] = i
        if s["status"] != "done":
            s["status"] = "next" if s is first else "todo"
        s["who_label"], s["who_label_el"] = WHO_WORDS[s["who"]]

    return {
        "goal_id": g["id"],
        "kind": g["big"]["kind"] if big else "simple",
        "name": g["name"],
        "name_el": g.get("name_el", g["name"]),
        "target_cents": target,
        "saved_cents": saved,
        "left_cents": left,
        "target_date": g["target_date"],
        "price_cents": int(g["big"]["price_cents"]) if big else target,
        "progress_pct": min(100, round(saved * 100 / target)) if target else 100,
        "monthly_needed_cents": need,
        "planned_cents": base,
        "capacity_cents": capacity,
        "affordable": fits or left == 0,
        "affordable_with_path": fits_with or left == 0,
        "affordable_en": aff[0],
        "affordable_el": aff[1],
        "freed_cents": freed_total,
        "to_free_cents": to_free,
        "reach": {
            "without": without.isoformat() if without else None,
            "with": with_.isoformat() if with_ else None,
            "months_without": without_m,
            "months_with": with_m,
            "months_sooner": sooner or 0,
            "on_time_without": bool(without and without <= by) if not big else None,
            "on_time_with": bool(with_ and with_ <= by) if not big else None,
        },
        "headline_en": head[0],
        "headline_el": head[1],
        "done": sum(1 for s in required if s["status"] == "done"),
        "total": len(required),
        "steps": steps,
        "indicative_en": INDICATIVE[0],
        "indicative_el": INDICATIVE[1],
    }


def _base(
    id_: str,
    who: str,
    partner: str,
    done: bool,
    title: tuple[str, str],
    how: tuple[str, str],
    brings: tuple[str, str],
    action: dict | None,
    optional: bool = False,
    **extra: Any,
) -> dict:
    return {
        "id": id_,
        "who": who,
        "partner": partner,
        "status": "done" if done else "todo",
        "optional": optional,
        "title": title[0],
        "title_el": title[1],
        "how": how[0],
        "how_el": how[1],
        "brings": brings[0],
        "brings_el": brings[1],
        "action": action,
        **extra,
    }


def _step_save(g: dict, base: int, so: dict | None) -> dict:
    gid = g["id"]
    if so:
        start = date.fromisoformat(so["start_date"])
        title = (
            f"Saving {eur(int(so['amount_cents']))} a month with Bank of Cyprus",
            f"Αποταμιεύετε {eur(int(so['amount_cents']), 'el')} τον μήνα με την Τράπεζα Κύπρου",
        )
        how = (
            f"Standing order from {day(start)} {start.year}, into your savings pocket.",
            f"Πάγια εντολή από {day(start, 'el')} {start.year}, στον αποταμιευτικό σας λογαριασμό.",
        )
        return _base(
            "save",
            "boc",
            "boc",
            True,
            title,
            how,
            BRINGS["save"],
            None,
            amount_cents=int(so["amount_cents"]),
        )
    title = (
        f"Open a Bank of Cyprus savings pocket and save {eur(base)} on the 1st",
        f"Ανοίξτε αποταμιευτικό στην Τράπεζα Κύπρου και βάζετε {eur(base, 'el')} την 1η",
    )
    how = (
        "After payday, on the 1st of every month, Bank of Cyprus moves it from your current "
        "account to savings. You can stop it any time.",
        "Μετά τον μισθό, την 1η κάθε μήνα, η Τράπεζα Κύπρου τα μεταφέρει από τον τρεχούμενο στον "
        "αποταμιευτικό. Μπορείτε να το σταματήσετε όποτε θέλετε.",
    )
    action = {
        "kind": "post",
        "path": f"/personal/goals/{gid}/standing-order",
        "body": {"amount_cents": base, "frequency": "MONTHLY"},
        "label": f"Yes, save {eur(base)} a month",
        "label_el": f"Ναι, {eur(base, 'el')} κάθε μήνα",
        "confirm": f"Bank of Cyprus moves {eur(base)} to savings for {g['name']} on the 1st "
        "of every month, starting next month.",
        "confirm_el": f"Η Τράπεζα Κύπρου μεταφέρει {eur(base, 'el')} στις αποταμιεύσεις για "
        f"«{g.get('name_el', g['name'])}» την 1η κάθε μήνα, από τον επόμενο μήνα.",
    }
    return _base("save", "boc", "boc", False, title, how, BRINGS["save"], action, amount_cents=base)


def _step_free_up(
    g: dict,
    cuts: list[dict],
    to_free: int,
    extra: int,
    left: int,
    base: int,
    today: date,
    big: bool,
) -> dict:
    gid = g["id"]
    open_cuts = [c for c in cuts if c["status"] == "open"]
    done = to_free < MIN_ORDER_CENTS or left == 0
    if done and extra:
        title = (
            f"{eur(extra)} a month freed up and going to this goal",
            f"{eur(extra, 'el')} τον μήνα ελευθερώθηκαν και πάνε σε αυτόν τον στόχο",
        )
    elif done:
        title = ("Nothing more to cut right now", "Τίποτα άλλο να κόψετε προς το παρόν")
    else:
        title = (f"Free up {eur(to_free)} a month", f"Ελευθερώστε {eur(to_free, 'el')} τον μήνα")
    n_open = len(open_cuts)
    sooner_m = months_to(left, base) or 0
    with_m = months_to(left, base + extra + to_free) or 0
    gain = max(0, sooner_m - with_m)
    if done:
        how = (
            (
                "Pyxis made the changes; Bank of Cyprus moves the money to this goal every month."
                if extra
                else "Pyxis keeps looking and tells you when it finds something."
            ),
            (
                "Η Pyxis έκανε τις αλλαγές· η Τράπεζα Κύπρου μεταφέρει τα χρήματα σε αυτόν τον "
                "στόχο κάθε μήνα."
                if extra
                else "Η Pyxis συνεχίζει να ψάχνει και σας λέει όταν βρει κάτι."
            ),
        )
        return _base(
            "free_up",
            "pyxis",
            "jinius",
            True,
            title,
            how,
            BRINGS["free_up"],
            None,
            amount_cents=extra,
            cuts=cuts,
            gain_months=0,
        )
    how = (
        f"{n_open} change{'s' if n_open != 1 else ''} Pyxis and Jinius found in your spending"
        + (f": reach it {_n_months(gain, 'en')} sooner." if gain else "."),
        f"{n_open} {'αλλαγή' if n_open == 1 else 'αλλαγές'} που βρήκαν η Pyxis και το Jinius στα "
        "έξοδά σας" + (f": φτάνετε {_n_months(gain, 'el')} νωρίτερα." if gain else "."),
    )
    action = None
    if not done:
        action = {
            "kind": "post",
            "path": f"/personal/goals/{gid}/path/free-up",
            "body": {},
            "label": f"Yes, free up {eur(to_free)} a month",
            "label_el": f"Ναι, να ελευθερωθούν {eur(to_free, 'el')} τον μήνα",
            "confirm": f"Pyxis makes the {n_open} changes below (Jinius only asks for prices) "
            f"and Bank of Cyprus moves {eur(to_free)} a month to {g['name']} with a second "
            "standing order.",
            "confirm_el": f"Η Pyxis κάνει τις {n_open} αλλαγές παρακάτω (το Jinius μόνο ζητά "
            f"τιμές) και η Τράπεζα Κύπρου μεταφέρει {eur(to_free, 'el')} τον μήνα στον στόχο "
            f"«{g.get('name_el', g['name'])}» με δεύτερη πάγια εντολή.",
        }
    return _base(
        "free_up",
        "pyxis",
        "jinius",
        done,
        title,
        how,
        BRINGS["free_up"],
        action,
        amount_cents=to_free,
        cuts=cuts,
        gain_months=gain,
    )


def _step_jinius(j: dict) -> dict:
    if j["mode"] == "deal":
        item = j["item"]
        done = item["status"] == "switched"
        m = cut_monthly(int(item["saving_year_cents"]))
        title = (
            ("Asked Jinius for cheaper car insurance", "Ζητήσατε φθηνότερη ασφάλεια μέσω Jinius")
            if done
            else (
                f"Insure it for less through Jinius: about {eur(m)} a month less",
                f"Ασφαλίστε το φθηνότερα μέσω Jinius: περίπου {eur(m, 'el')} λιγότερα τον μήνα",
            )
        )
        how = (
            f"{item['candidate']['supplier']} offers the same cover for less.",
            f"Η {item['candidate']['supplier']} προσφέρει την ίδια κάλυψη φθηνότερα.",
        )
        action = (
            None
            if done
            else {
                "kind": "post",
                "path": f"/offers/savings/{item['id']}/switch",
                "body": {},
                "label": "Ask for prices",
                "label_el": "Ζητήστε τιμές",
                "confirm": f"Pyxis asks {item['candidate']['supplier']} for a price through Jinius "
                "Tenders. Nothing changes until you say yes.",
                "confirm_el": f"Η Pyxis ζητά τιμή από την {item['candidate']['supplier']} μέσω "
                "Jinius Tenders. Τίποτα δεν αλλάζει αν δεν πείτε ναι.",
            }
        )
        return _base(
            "jinius",
            "jinius",
            "jinius",
            done,
            title,
            how,
            BRINGS["jinius_deal"],
            action,
            amount_cents=m,
        )
    x = j["listing"]
    inst = j.get("instalments") or {}
    total = int(x["total_cents"])
    big = j.get("for_big", False)
    if j.get("ordered"):
        title = (f"Ordered on Jinius: {x['title']}", f"Παραγγελία στο Jinius: {x['title_el']}")
    elif big:
        title = (
            f"Furnish it on Jinius: {x['title']} for {eur(total)}",
            f"Επιπλώστε το μέσω Jinius: {x['title_el']} με {eur(total, 'el')}",
        )
    else:
        title = (
            f"Or buy it now on Jinius: {x['title']} for {eur(total)}",
            f"Ή αγοράστε το τώρα στο Jinius: {x['title_el']} με {eur(total, 'el')}",
        )
    if inst.get("available"):
        n, m = int(inst["instalments"]), int(inst["monthly_cents"])
        free = float(inst.get("apr") or 0) == 0
        how = (
            f"Pay in {n} instalments of {eur(m)}"
            + (", interest-free" if free else "")
            + f", with Bank of Cyprus. Sold by {x['merchant']}, delivered in "
            f"{x['delivery_days']} days.",
            f"Πληρώστε σε {n} δόσεις των {eur(m, 'el')}"
            + (" άτοκα" if free else "")
            + f", με την Τράπεζα Κύπρου. Από {x['merchant']}, παράδοση σε "
            f"{x['delivery_days']} ημέρες.",
        )
    else:
        how = (
            f"Sold by {x['merchant']}, delivered in {x['delivery_days']} days. Pay when "
            "you've saved it.",
            f"Από {x['merchant']}, παράδοση σε {x['delivery_days']} ημέρες. Πληρώστε όταν τα "
            "έχετε μαζέψει.",
        )
    action = (
        None
        if j.get("ordered")
        else {
            "kind": "jinius",
            "listing_id": x["id"],
            "query": j["query"],
            "label": "See it on Jinius",
            "label_el": "Δείτε το στο Jinius",
        }
    )
    return _base(
        "jinius",
        "jinius",
        "jinius",
        bool(j.get("ordered")),
        title,
        how,
        BRINGS["jinius_buy"],
        action,
        optional=not big,
        amount_cents=total,
        listing=x,
        instalments=inst or None,
    )


def _step_boc(g: dict, loan: dict) -> dict:
    gid = g["id"]
    app_ = loan.get("application")
    status_done = bool(app_ and app_.get("status") in ("decided", "accepted"))
    if g.get("big"):
        home = g["big"]["kind"] == "mortgage"
        what = ("mortgage", "στεγαστικό") if home else ("car loan", "δάνειο αυτοκινήτου")
        years = int(loan["term_months"]) // 12
        title = (
            f"Get pre-approved for your {what[0]}: about {eur(loan['monthly_cents'])} a month",
            f"Πάρτε προέγκριση για {what[1]}: περίπου {eur(loan['monthly_cents'], 'el')} τον μήνα",
        )
        how = (
            f"Bank of Cyprus lends {eur(loan['amount_cents'])} over {years} years at about "
            f"{loan['apr'] * 100:.1f}% a year (indicative)."
            + (
                f" It replaces your rent of about {eur(loan['rent_replaced_cents'])}."
                if loan.get("rent_replaced_cents")
                else ""
            ),
            f"Η Τράπεζα Κύπρου δανείζει {eur(loan['amount_cents'], 'el')} σε {years} χρόνια με "
            f"περίπου {_pct_el(loan['apr'])}% τον χρόνο (ενδεικτικά)."
            + (
                f" Αντικαθιστά το ενοίκιο των περίπου {eur(loan['rent_replaced_cents'], 'el')}."
                if loan.get("rent_replaced_cents")
                else ""
            ),
        )
        brings = BRINGS["boc_big"]
        optional = False
        label = (f"Get pre-approved for your {what[0]}", f"Προέγκριση για {what[1]}")
    else:
        term = int(loan["term_months"])
        title = (
            f"Only if you need it sooner: a Bank of Cyprus loan of about "
            f"{eur(loan['monthly_cents'])} a month",
            f"Μόνο αν το χρειάζεστε νωρίτερα: δάνειο από την Τράπεζα Κύπρου με περίπου "
            f"{eur(loan['monthly_cents'], 'el')} τον μήνα",
        )
        how = (
            f"{eur(loan['amount_cents'])} over {term} months at about "
            f"{loan['apr'] * 100:.1f}% a year (indicative): {eur(loan['interest_cents'])} in "
            "interest that saving would keep in your pocket.",
            f"{eur(loan['amount_cents'], 'el')} σε {term} μήνες με περίπου "
            f"{_pct_el(loan['apr'])}% τον χρόνο (ενδεικτικά): "
            f"{eur(loan['interest_cents'], 'el')} τόκοι που με την αποταμίευση μένουν σε "
            "εσάς.",
        )
        brings = BRINGS["boc_loan"]
        optional = True
        label = ("See what Bank of Cyprus offers", "Δείτε τι προσφέρει η Τράπεζα Κύπρου")
        status_done = bool(app_)
    if app_ and not status_done:
        title = (
            f"Bank of Cyprus: {app_.get('status_en', '')}",
            f"Τράπεζα Κύπρου: {app_.get('status_el', '')}",
        )
    action = {"kind": "link", "href": loan["href"], "label": label[0], "label_el": label[1]}
    if app_:
        action = {
            "kind": "link",
            "href": f"/personal/loans?application={app_['id']}",
            "label": "See the application",
            "label_el": "Δείτε την αίτηση",
        }
    return _base(
        "boc",
        "boc",
        "boc",
        status_done,
        title,
        how,
        brings,
        action,
        optional=optional,
        amount_cents=int(loan["amount_cents"]),
        loan=loan,
        goal=gid,
    )


def personal_loan(left: int) -> dict:
    """The optional Bank of Cyprus personal loan for what's left of a simple goal (indicative)."""
    term = loan_term(left)
    monthly = monthly_payment(left, PERSONAL_LOAN_APR, term)
    return {
        "amount_cents": left,
        "term_months": term,
        "apr": PERSONAL_LOAN_APR,
        "monthly_cents": monthly,
        "interest_cents": max(0, monthly * term - left),
    }
