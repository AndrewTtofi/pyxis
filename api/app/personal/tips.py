"""Spending tips: one decision card per category, next to the numbers on /personal/spending.

Each tip has one clear action, and says who it helps:
- a same-quality swap on the Jinius Marketplace (groceries, mobile plan, car insurance) or Jinius
  picks (coffee for home): the action opens that deal, where switching or buying is its own
  audited step;
- subscriptions you don't use: opens Save, where cancelling is a suggestion you approve;
- eating out went up: put the same amount into your first goal now (moves money current →
  savings, audited);
- fuel: ask Bank of Cyprus about a card with cashback on fuel (a request the bank follows up,
  audited; nothing is signed or paid).
Pure functions over the scenario and the saved state; decisions live in `state["tips"]`.
The cashback rate is an illustrative example, not an offer.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from app.agents.text import eur
from app.assistant.intents import normalise
from app.personal import engine
from app.personal.engine import PersonalError
from app.personal.scenario import PersonalScenario, month_start

FUEL = re.compile(r"petrolina|\beko\b|\besso\b|\bshell\b|\bfuel|petrol|καυσιμ|πρατηρι")
FUEL_CASHBACK_PCT = 3  # illustrative example rate
MIN_FUEL_MONTH_CENTS = 5_000  # suggest the card from €50 a month on fuel
EATING_UP_MIN_CENTS = 3_000  # eating out at least €30 above last month
TOPUP_ROUND = 1_000  # whole tens of euros
TOPUP_MAX_CENTS = 30_000
SWAPS = {  # offers item category -> personal spending category
    "groceries": "groceries",
    "mobile_plan": "bills",
    "insurance_car": "transport",
}


def decisions(state: dict) -> dict[str, dict]:
    return state.setdefault("tips", {})


def _ym(d) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _tip(
    id_: str,
    category: str,
    partner: str,
    title: tuple[str, str],
    why: tuple[str, str],
    figure_cents: int,
    figure: str,
    action: dict[str, Any],
    hint: tuple[str, str],
    payload: dict | None = None,
) -> dict[str, Any]:
    return {
        "id": id_,
        "category": category,
        "partner": partner,  # jinius | boc | pyxis: who the action goes through
        "title": title[0],
        "title_el": title[1],
        "why": why[0],
        "why_el": why[1],
        "figure_cents": figure_cents,
        "figure": figure,  # year (saved or back a year) | now (moved now) | price (to buy)
        "action": action,
        "hint": hint[0],
        "hint_el": hint[1],
        "status": "proposed",
        "payload": payload or {},
    }


def _link(href: str, label: tuple[str, str]) -> dict[str, Any]:
    return {"type": "link", "href": href, "label": label[0], "label_el": label[1]}


def _do(label: tuple[str, str], confirm: tuple[str, str]) -> dict[str, Any]:
    return {
        "type": "do",
        "label": label[0],
        "label_el": label[1],
        "confirm": confirm[0],
        "confirm_el": confirm[1],
    }


def candidates(
    sc: PersonalScenario, state: dict, offers: dict, picks: dict
) -> list[dict[str, Any]]:
    """Tips that apply now (ignoring decisions)."""
    out: list[dict[str, Any]] = []
    txs = engine.transactions(sc, state)
    spend = engine._spend_by_month(txs)
    this_m, last_m = _ym(sc.today), _ym(month_start(sc.today, 1))
    full = engine._months(sc)

    def month(cat: str, ym: str) -> int:
        return spend.get(ym, {}).get(cat, 0)

    # Same-quality swaps on the Jinius Marketplace (the offers page does the switching).
    for item in offers.get("items", []):
        cat = SWAPS.get(item["category"])
        if cat is None or item["status"] != "open":
            continue
        saving, who = item["saving_year_cents"], item["candidate"]["supplier"]
        label, label_el = item["label"], item["label_el"]
        if cat == "groceries":
            up = month(cat, this_m) - month(cat, last_m)
            avg = engine._avg(spend, full, (cat,))
            title = (
                (
                    f"Groceries: up {eur(up)} on last month",
                    f"Σούπερ μάρκετ: {eur(up, 'el')} περισσότερα από τον προηγούμενο μήνα",
                )
                if up > 0
                else (
                    f"Groceries: about {eur(avg)} a month",
                    f"Σούπερ μάρκετ: περίπου {eur(avg, 'el')} τον μήνα",
                )
            )
        else:
            title = (
                f"{label.capitalize()}: same quality for less",
                f"{label_el.capitalize()}: ίδια ποιότητα, χαμηλότερη τιμή",
            )
        out.append(
            _tip(
                f"tip-swap-{item['category']}",
                cat,
                "jinius",
                title,
                (
                    f"{who} on Jinius has the same quality for your {label}. "
                    f"You'd save about {eur(saving)} a year.",
                    f"Το {who} στο Jinius έχει την ίδια ποιότητα για {label_el}. "
                    f"Θα γλιτώνατε περίπου {eur(saving, 'el')} τον χρόνο.",
                ),
                saving,
                "year",
                _link("/personal/offers#save", ("See the swap", "Δείτε την αλλαγή")),
                (
                    f"Save {eur(saving)} a year on Jinius",
                    f"Γλιτώστε {eur(saving, 'el')} τον χρόνο στο Jinius",
                ),
            )
        )

    # Subscriptions nobody uses (cancelling them is a suggestion on Save).
    unused = [s for s in engine.subscriptions(state, sc) if s["flag"] in ("unused", "duplicate")]
    if unused:
        n = len(unused)
        monthly = sum(s["monthly_cents"] for s in unused)
        names = ", ".join(s["merchant"] for s in unused)
        out.append(
            _tip(
                "tip-subs-unused",
                "subscriptions",
                "pyxis",
                (
                    f"Subscriptions: {n} you don't use"
                    if n > 1
                    else "Subscriptions: 1 you don't use",
                    f"Συνδρομές: {n} που δεν χρησιμοποιείτε"
                    if n > 1
                    else "Συνδρομές: 1 που δεν χρησιμοποιείτε",
                ),
                (
                    f"{names}: {eur(monthly)} a month for things you don't use. "
                    "Cancel them on Save.",
                    f"{names}: {eur(monthly, 'el')} τον μήνα για ό,τι δεν χρησιμοποιείτε. "
                    "Ακυρώστε τα στην Αποταμίευση.",
                ),
                monthly * 12,
                "year",
                _link("/personal/save", ("Review them", "Δείτε τες")),
                (
                    f"{n} unused: {eur(monthly * 12)} a year",
                    f"{n} αχρησιμοποίητες: {eur(monthly * 12, 'el')} τον χρόνο",
                ),
            )
        )

    # Eating out went up: put the same into a goal now.
    up = month("eating_out", this_m) - month("eating_out", last_m)
    have = engine.balances(state, sc)["cur"]
    amount = min(TOPUP_MAX_CENTS, up // TOPUP_ROUND * TOPUP_ROUND)
    if up >= EATING_UP_MIN_CENTS and amount <= have:
        goal = next(iter(state["goals"]), None)
        where = (f"“{goal['name']}”", f"«{goal['name']}»") if goal else ("savings", "αποταμιεύσεις")
        out.append(
            _tip(
                "tip-eating-goal",
                "eating_out",
                "boc",
                (
                    f"Eating out: up {eur(up)} on last month",
                    f"Φαγητό έξω: {eur(up, 'el')} περισσότερα από τον προηγούμενο μήνα",
                ),
                (
                    f"Put {eur(amount)} into {where[0]} now, so the extra spending doesn't slow "
                    "you down. It moves from your current account to savings.",
                    f"Βάλτε {eur(amount, 'el')} στο {where[1]} τώρα, για να μη σας καθυστερήσουν "
                    "τα επιπλέον έξοδα. Μεταφέρονται από τον τρεχούμενο στον αποταμιευτικό.",
                ),
                amount,
                "now",
                _do(
                    (f"Put {eur(amount)} in", f"Βάλτε {eur(amount, 'el')}"),
                    (
                        f"Move {eur(amount)} from your current account to savings for {where[0]}?",
                        f"Μεταφορά {eur(amount, 'el')} από τον τρεχούμενο στις αποταμιεύσεις για "
                        f"{where[1]};",
                    ),
                ),
                (f"Up {eur(up)}: top up your goal", f"+{eur(up, 'el')}: ενισχύστε τον στόχο σας"),
                {"amount_cents": amount, "goal_id": goal["id"] if goal else None},
            )
        )

    # Coffee out often: beans for home on Jinius.
    coffee = next((i for i in picks.get("interests", []) if i["key"] == "coffee"), None)
    beans = next((x for x in picks.get("items", []) if x["interest"] == "coffee"), None)
    if coffee and beans and coffee["monthly_cents"] >= 2_000:
        monthly = coffee["monthly_cents"]
        out.append(
            _tip(
                "tip-coffee-picks",
                "eating_out",
                "jinius",
                (
                    f"Coffee out: about {eur(monthly)} a month",
                    f"Καφές έξω: περίπου {eur(monthly, 'el')} τον μήνα",
                ),
                (
                    f"{beans['title']} from {beans['merchant']} on Jinius: "
                    f"{eur(beans['total_cents'])}. {beans['reason']}.",
                    f"{beans['title_el']} από {beans['merchant']} στο Jinius: "
                    f"{eur(beans['total_cents'], 'el')}. {beans['reason_el']}.",
                ),
                beans["total_cents"],
                "price",
                _link("/personal/offers#picks", ("See coffee picks", "Δείτε επιλογές για καφέ")),
                (
                    f"Coffee for home on Jinius from {eur(beans['total_cents'])}",
                    f"Καφές για το σπίτι στο Jinius από {eur(beans['total_cents'], 'el')}",
                ),
            )
        )

    # Fuel: a Bank of Cyprus card with cashback on fuel.
    since = (sc.today - timedelta(days=90)).isoformat()
    fuel = -sum(
        t["amount_cents"]
        for t in txs
        if t["amount_cents"] < 0 and t["date"] >= since and FUEL.search(normalise(t["merchant"]))
    )
    fuel_month = round(fuel / 3 / 100) * 100  # whole euros
    if fuel_month >= MIN_FUEL_MONTH_CENTS:
        back = round(fuel_month * 12 * FUEL_CASHBACK_PCT / 100 / 100) * 100
        out.append(
            _tip(
                "tip-fuel-card",
                "transport",
                "boc",
                (
                    f"Fuel: about {eur(fuel_month)} a month",
                    f"Καύσιμα: περίπου {eur(fuel_month, 'el')} τον μήνα",
                ),
                (
                    f"A Bank of Cyprus card with {FUEL_CASHBACK_PCT}% back on fuel (example rate) "
                    f"would give you about {eur(back)} a year back.",
                    f"Μια κάρτα Τράπεζας Κύπρου με {FUEL_CASHBACK_PCT}% επιστροφή στα καύσιμα "
                    f"(ενδεικτικό ποσοστό) θα σας επέστρεφε περίπου {eur(back, 'el')} τον χρόνο.",
                ),
                back,
                "year",
                _do(
                    ("Ask Bank of Cyprus", "Ρωτήστε την Τράπεζα Κύπρου"),
                    (
                        "Send Bank of Cyprus a request for a card with cashback on fuel? They "
                        "contact you; nothing is signed or paid now.",
                        "Να σταλεί αίτημα στην Τράπεζα Κύπρου για κάρτα με επιστροφή στα καύσιμα; "
                        "Θα επικοινωνήσουν μαζί σας· τίποτα δεν υπογράφεται ούτε πληρώνεται τώρα.",
                    ),
                ),
                (
                    f"Get about {eur(back)} a year back",
                    f"Πάρτε πίσω περίπου {eur(back, 'el')} τον χρόνο",
                ),
                {"fuel_month_cents": fuel_month, "cashback_pct": FUEL_CASHBACK_PCT},
            )
        )
    return out


def public(t: dict) -> dict:
    return {k: v for k, v in t.items() if k != "payload"}


def tips(sc: PersonalScenario, state: dict, offers: dict, picks: dict) -> list[dict]:
    """Open tips first (biggest figure first), then decided ones (as decided)."""
    done = decisions(state)
    live = [public(t) for t in candidates(sc, state, offers, picks) if t["id"] not in done]
    live.sort(key=lambda t: (-t["figure_cents"], t["id"]))
    return live + list(done.values())


def _find(sc: PersonalScenario, state: dict, tid: str, offers: dict, picks: dict) -> dict:
    done = decisions(state)
    if tid in done:
        raise PersonalError(409, f"Already {done[tid]['status']}")
    t = next((c for c in candidates(sc, state, offers, picks) if c["id"] == tid), None)
    if t is None:
        raise PersonalError(404, "Tip not found")
    return t


def approve(
    sc: PersonalScenario, state: dict, tid: str, offers: dict, picks: dict
) -> tuple[dict, str, str, dict]:
    """Do what the tip says. Returns (tip, summary EN, summary EL, audit details)."""
    t = _find(sc, state, tid, offers, picks)
    if t["action"]["type"] != "do":
        raise PersonalError(400, "This tip opens a page; there's nothing to approve")
    p = t["payload"]
    if t["id"] == "tip-eating-goal":
        cents = p["amount_cents"]
        goal = next((g for g in state["goals"] if g["id"] == p["goal_id"]), None)
        if goal is not None:
            engine.contribute(sc, state, goal["id"], cents)
            en = f"Moved {eur(cents)} to savings for {goal['name']} (eating out went up)"
            el = (
                f"Μεταφορά {eur(cents, 'el')} στις αποταμιεύσεις για «{goal['name']}» "
                "(αυξήθηκε το φαγητό έξω)"
            )
        else:
            engine._need_cash(state, cents, sc)
            engine._transfer(state, sc.today, cents, "sav", "Transfer to savings · Pyxis")
            en = f"Moved {eur(cents)} from current account to savings (eating out went up)"
            el = (
                f"Μεταφορά {eur(cents, 'el')} από τον τρεχούμενο στον αποταμιευτικό "
                "(αυξήθηκε το φαγητό έξω)"
            )
        done = ("Done: moved to savings", "Έγινε: μεταφέρθηκαν στις αποταμιεύσεις")
    elif t["id"] == "tip-fuel-card":
        en = (
            f"Asked Bank of Cyprus about a card with {p['cashback_pct']}% back on fuel "
            f"(about {eur(p['fuel_month_cents'])} a month on fuel)"
        )
        el = (
            f"Αίτημα στην Τράπεζα Κύπρου για κάρτα με {p['cashback_pct']}% επιστροφή στα "
            f"καύσιμα (περίπου {eur(p['fuel_month_cents'], 'el')} τον μήνα σε καύσιμα)"
        )
        done = (
            "Sent to Bank of Cyprus: they'll contact you",
            "Στάλθηκε στην Τράπεζα Κύπρου: θα επικοινωνήσουν μαζί σας",
        )
    else:  # pragma: no cover - every "do" tip is handled above
        raise PersonalError(400, "Unknown tip")
    snap = public(t) | {"status": "approved", "done": done[0], "done_el": done[1]}
    decisions(state)[tid] = snap
    return snap, en, el, {"kind": t["id"], "partner": t["partner"], **p}


def dismiss(sc: PersonalScenario, state: dict, tid: str, offers: dict, picks: dict) -> dict:
    t = _find(sc, state, tid, offers, picks)
    snap = public(t) | {"status": "dismissed"}
    decisions(state)[tid] = snap
    return snap
