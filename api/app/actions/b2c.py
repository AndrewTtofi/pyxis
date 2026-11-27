"""Next best moves for the personal-side features (B2C), plugged into app/actions/engine.py:

- Business: "Give your staff Pyxis free" (app/staff), then "Invite your staff to Bank of Cyprus
  salary accounts" while some still bank elsewhere.
- Personal: "Start saving for your home deposit: €X a month gets you there by <month>" (a template
  plan from this household's numbers, or the big goal's standing order), "At this pace you're
  ready for a mortgage pre-approval in N months", and "Get pre-approved" once ready.

Worded as the customer's benefit; every write behind them is an existing audited endpoint.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.agents.text import eur

FIT = {"staff": 9.0, "big_goal": 21.0}


def _cand(**kw: Any):
    from app.actions.engine import Candidate

    return Candidate(**kw)


def staff_candidates(db: Session) -> list:
    try:
        from app.staff import incentives, service

        ov = service.overview(db)
    except Exception:  # noqa: BLE001 - a broken neighbour must not break the home page
        return []
    c = ov["counts"]
    n = c["total"]
    bonus = incentives.WELCOME_BONUS_CENTS
    if c["invited"] < n:
        return [_cand(
            id="staff:invite", partner="boc", kind="staff",
            title=("Give your staff Pyxis free",
                   "Δώστε δωρεάν την Pyxis στο προσωπικό σας"),
            why=(f"Your {n} staff are paid through Bank of Cyprus. Each gets a free personal Pyxis "
                 f"and a free salary account: no fee for a year, salary a day earlier, a "
                 f"{eur(bonus)} welcome bonus (illustrative). You share names and a phone or "
                 "email only, never salaries.",
                 f"Οι {n} συνεργάτες σας πληρώνονται μέσω της Τράπεζας Κύπρου. Ο καθένας παίρνει "
                 "δωρεάν προσωπική Pyxis και δωρεάν λογαριασμό μισθοδοσίας: χωρίς χρέωση για έναν "
                 f"χρόνο, μισθός μία μέρα νωρίτερα, μπόνους {eur(bonus, 'el')} (ενδεικτικά). "
                 "Δίνετε μόνο ονόματα και τηλέφωνο ή email, ποτέ μισθούς."),
            cta=("Invite my staff", "Πρόσκληση προσωπικού"),
            done=("Opened", "Άνοιξε"),
            benefit_label=(f"{n} people, free", f"{n} άτομα, δωρεάν"),
            method=None, href="/staff",
        )]  # fmt: skip
    if c["at_boc"] < n:
        b = ov["owner_benefit"]
        return [_cand(
            id="staff:accounts", partner="boc", kind="staff",
            title=("Invite your staff to Bank of Cyprus salary accounts",
                   "Προσκαλέστε το προσωπικό σε λογαριασμούς μισθοδοσίας της Τράπεζας Κύπρου"),
            why=(f"{c['at_boc']} of {n} now bank with Bank of Cyprus. {b['lines_en'][2]}.",
                 f"{c['at_boc']} από {n} έχουν πια λογαριασμό στην Τράπεζα Κύπρου. "
                 f"{b['lines_el'][2]}."),
            cta=("See who's left", "Δείτε ποιοι μένουν"),
            done=("Opened", "Άνοιξε"),
            benefit_label=(f"{c['at_boc']} of {n} at Bank of Cyprus",
                           f"{c['at_boc']} από {n} στην Τράπεζα Κύπρου"),
            method=None, href="/staff",
        )]  # fmt: skip
    return []


def _month(d: date, lang: str) -> str:
    from app.personal.big_goals import month_year

    return month_year(d, lang)


def big_goal_candidates(db: Session) -> list:
    """Home and car: start, keep going, get pre-approved."""
    try:
        from app.personal import big_goals as B
        from app.routers.big_goals import big_list

        data = big_list(db)
        # The personal state row may have just been created: end the transaction now, so an
        # async caller never holds that lock while other requests run.
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
        return []
    out = []
    have = {g["big"]["template"] for g in data["goals"]}
    for tpl in data["big"]:
        if tpl["key"] in have:
            continue
        ex = tpl["example"]
        when = date.fromisoformat(str(ex["ready_by"]))
        home = tpl["key"] == "home"
        what = ("your home deposit", "την προκαταβολή για σπίτι") if home else (
            "a car", "αυτοκίνητο")  # fmt: skip
        out.append(_cand(
            id=f"big_goal:start:{tpl['key']}", partner="boc", kind="big_goal",
            title=(f"Start saving for {what[0]}: {eur(ex['monthly_cents'])} a month gets you "
                   f"there by {_month(when, 'en')}",
                   f"Ξεκινήστε να μαζεύετε για {what[1]}: {eur(ex['monthly_cents'], 'el')} τον "
                   f"μήνα και φτάνετε ως τον {B.MONTHS_EL_ACC[when.month - 1]} {when.year}"),
            why=(f"A {eur(tpl['price_cents'])} {'home' if home else 'car'} needs a "
                 f"{eur(ex['deposit_cents'])} deposit ({tpl['deposit_pct']}%, indicative). Bank of "
                 "Cyprus saves it for you every month, then lends the rest.",
                 f"{'Ένα σπίτι' if home else 'Ένα αυτοκίνητο'} {eur(tpl['price_cents'], 'el')} "
                 f"θέλει προκαταβολή {eur(ex['deposit_cents'], 'el')} ({tpl['deposit_pct']}%, "
                 "ενδεικτικά). Η Τράπεζα Κύπρου τη μαζεύει για εσάς κάθε μήνα και μετά δανείζει "
                 "τα υπόλοιπα."),
            cta=("Set my target", "Ορισμός στόχου"),
            done=("Opened", "Άνοιξε"),
            benefit_kind="monthly",
            benefit_label=(f"Ready by {_month(when, 'en')}",
                           f"Έτοιμο τον {B.MONTHS_EL_ACC[when.month - 1]} {when.year}"),
            fit_adjust=0.0 if home else -3.0,
            method=None, href=f"/personal/goals?template={tpl['key']}",
        ))  # fmt: skip
    for g in data["goals"]:
        r = g["readiness"]
        loan = ("mortgage", "στεγαστικό") if g["big"]["kind"] == "mortgage" else (
            "car loan", "δάνειο αυτοκινήτου")  # fmt: skip
        if not g.get("standing_order"):
            monthly = int(g["big"]["monthly_cents"])
            when = date.fromisoformat(str(g["target_date"]))
            out.append(_cand(
                id=f"big_goal:standing_order:{g['id']}", partner="boc", kind="big_goal",
                title=(f"Start saving for {g['name']}: {eur(monthly)} a month gets you there by "
                       f"{_month(when, 'en')}",
                       f"Ξεκινήστε για «{g['name_el']}»: {eur(monthly, 'el')} τον μήνα και φτάνετε "
                       f"ως τον {B.MONTHS_EL_ACC[when.month - 1]} {when.year}"),
                why=("Bank of Cyprus moves it to savings every month with a standing order. "
                     + r["sentence_en"],
                     "Η Τράπεζα Κύπρου το μεταφέρει στις αποταμιεύσεις κάθε μήνα με πάγια εντολή. "
                     + r["sentence_el"]),
                cta=("Yes, save it every month", "Ναι, κάθε μήνα"),
                done=("Standing order set up", "Η πάγια εντολή δημιουργήθηκε"),
                benefit_kind="monthly",
                benefit_label=(r["progress_en"], r["progress_el"]),
                path=f"/personal/goals/{g['id']}/standing-order",
                body={"amount_cents": monthly, "frequency": "MONTHLY"}, amount_cents=monthly,
            ))  # fmt: skip
        elif r["ready"] and not r["application"]:
            out.append(_cand(
                id=f"big_goal:preapprove:{g['id']}", partner="boc", kind="big_goal",
                title=(f"Get pre-approved for your {loan[0]}",
                       f"Πάρτε προέγκριση για {loan[1]}"),
                why=(r["sentence_en"], r["sentence_el"]),
                cta=("Get pre-approved", "Προέγκριση"), done=("Opened", "Άνοιξε"),
                fit_adjust=5.0, method=None, href=f"/personal/goals?goal={g['id']}",
            ))  # fmt: skip
        elif r["fits"] and not r["application"]:
            out.append(_cand(
                id=f"big_goal:pace:{g['id']}", partner="boc", kind="big_goal",
                title=(f"At this pace you're ready for a {loan[0]} pre-approval in "
                       f"{r['months_to_ready']} months",
                       f"Με αυτόν τον ρυθμό, σε {r['months_to_ready']} μήνες μπορείτε να ζητήσετε "
                       f"προέγκριση για {loan[1]}"),
                why=(r["progress_en"] + ". " + r["sentence_en"],
                     r["progress_el"] + ". " + r["sentence_el"]),
                cta=("See my plan", "Το πλάνο μου"), done=("Opened", "Άνοιξε"),
                fit_adjust=-10.0, method=None, href=f"/personal/goals?goal={g['id']}",
            ))  # fmt: skip
    return out
