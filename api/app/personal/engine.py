"""Personal finance engine: pure functions over the demo scenario plus the user's saved state.

Nothing here touches the database. `state` is the JSON document from `personal_state` (see
`default_state`); the router loads it, calls these functions, and saves what they change.

Rules, kept simple enough to say out loud:
- Essential monthly costs = average of the last 3 full months of rent, bills, groceries,
  transport and health. The emergency fund target is 6 x that; it is the savings balance not
  earmarked for a goal.
- "Needed in the next 30 days" = scheduled payments due in the next 30 days plus the average
  monthly variable spending (groceries, eating out, transport, shopping, leisure). We never
  count on the next salary.
- Idle cash = current account minus what's needed in the next 30 days (rounded down to €100).
- Investable = idle cash minus whatever it takes to bring the emergency fund to 3 months
  (the minimum before investing; 6 months stays the goal).
"""

from __future__ import annotations

import copy
import math
import re
from datetime import date, timedelta
from typing import Any

from app.agents.text import eur
from app.personal.scenario import (
    ACCOUNTS,
    CARD_BALANCE,
    CASH_RATE_PCT,
    CATEGORIES,
    DEFAULT_BUDGETS,
    DISNEY_ADS_CENTS,
    ESSENTIAL,
    SAVINGS_RATE_PCT,
    SUB_BY_KEY,
    SUBSCRIPTIONS,
    VARIABLE,
    PersonalScenario,
    build,
    month_end,
    month_start,
)

EMERGENCY_TARGET_MONTHS = 6
INVEST_MIN_EMERGENCY_MONTHS = 3
ROUND_TO = 10_000  # suggestions move whole hundreds of euros
MIN_IDLE_CENTS = 50_000  # don't bother suggesting a move below €500
EATING_OUT_BUDGET_CENTS = 15_000

DISCLAIMER = (
    "Illustrative guidance, not investment advice. Rates and returns are examples, not offers; "
    "investments can lose value. Talk to a licensed adviser before you invest."
)
DISCLAIMER_EL = (
    "Ενδεικτική καθοδήγηση, όχι επενδυτική συμβουλή. Τα επιτόκια και οι αποδόσεις είναι "
    "παραδείγματα, όχι προσφορές· οι επενδύσεις μπορεί να χάσουν αξία. Μιλήστε με "
    "αδειοδοτημένο σύμβουλο πριν επενδύσετε."
)


# ---- State ----------------------------------------------------------------------------
def default_state(demo: bool = True) -> dict[str, Any]:
    state = {
        "decided": {},  # suggestion id -> snapshot with status approved | dismissed
        "cancelled": [],  # subscription keys
        "sub_price": {},  # subscription key -> new monthly price
        "budgets": {},  # category -> cents (overrides DEFAULT_BUDGETS)
        "round_up": False,
        "moves": {"cur": 0, "sav": 0},  # balance deltas from actions in the app
        "extra_tx": [],  # transfers made in the app, newest last
        "goals": [
            {
                "id": 1,
                "name": "Summer in Crete",
                "target_cents": 240_000,
                "saved_cents": 60_000,
                "target_date": "2027-07-01",
            },
        ],
        "next_goal_id": 2,
        "holdings": [],
        "profile": {"risk": "balanced", "horizon_years": 10, "monthly_cents": 20_000},
        "bill_payments": {},  # household bill id -> payment made through Bank of Cyprus (B2)
    }
    if not demo:  # a real person starts with no goals
        state["goals"], state["next_goal_id"] = [], 1
    return state


def normalise(state: dict[str, Any] | None, demo: bool = True) -> dict[str, Any]:
    base = default_state(demo)
    if state:
        base.update(copy.deepcopy(state))
    return base


# ---- Building blocks ------------------------------------------------------------------
def _ym(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def transactions(sc: PersonalScenario, state: dict) -> list[dict]:
    """All transactions, newest first."""
    rows = [
        {
            "id": t.id,
            "date": t.date.isoformat(),
            "merchant": t.merchant,
            "category": t.category,
            "amount_cents": t.amount_cents,
        }
        for t in sc.transactions
    ]
    rows += [dict(t) for t in state["extra_tx"]]
    rows.sort(key=lambda r: (r["date"], r["id"].startswith("px"), _num(r["id"])), reverse=True)
    return rows


def _num(tx_id: str) -> int:
    digits = "".join(c for c in tx_id if c.isdigit())
    return int(digits) if digits else 0


def _spend_by_month(txs: list[dict]) -> dict[str, dict[str, int]]:
    """month -> category -> spent cents (positive). Transfers and income are not spending."""
    out: dict[str, dict[str, int]] = {}
    for t in txs:
        if t["amount_cents"] >= 0 or t["category"] in ("transfers", "income"):
            continue
        m = out.setdefault(t["date"][:7], {})
        m[t["category"]] = m.get(t["category"], 0) - t["amount_cents"]
    return out


def _income_by_month(txs: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for t in txs:
        if t["category"] == "income" and t["amount_cents"] > 0:
            out[t["date"][:7]] = out.get(t["date"][:7], 0) + t["amount_cents"]
    return out


def _full_months(today: date, n: int = 3) -> list[str]:
    return [_ym(month_start(today, back)) for back in range(1, n + 1)]


def _months(sc: PersonalScenario) -> list[str]:
    """The months averages are taken over: the last 3 full months, or (imported data) the full
    months the statement covers."""
    return sc.months or _full_months(sc.today)


def _avg(spend: dict[str, dict[str, int]], months: list[str], cats: tuple[str, ...]) -> int:
    total = sum(spend.get(m, {}).get(c, 0) for m in months for c in cats)
    return round(total / len(months))


def balances(state: dict, sc: PersonalScenario | None = None) -> dict[str, int]:
    out = {a["id"]: a["base_cents"] for a in (sc.accounts if sc else ACCOUNTS)}
    out.setdefault("cur", 0)
    out.setdefault("sav", 0)
    out["cur"] += state["moves"].get("cur", 0)
    out["sav"] += state["moves"].get("sav", 0)
    out["inv"] = sum(h["amount_cents"] for h in state["holdings"])
    return out


def accounts(state: dict, sc: PersonalScenario | None = None) -> list[dict]:
    bal = balances(state, sc)
    listed = sc.accounts if sc else ACCOUNTS
    rows = [
        {k: a[k] for k in ("id", "kind", "name", "name_el", "iban_masked")}
        | {"balance_cents": bal[a["id"]]}
        for a in listed
    ]
    if sc and not sc.demo and bal["sav"] and not any(a["id"] == "sav" for a in listed):
        # Money moved to savings in the app, with no savings account in the statement.
        rows.append(
            {
                "id": "sav",
                "kind": "savings",
                "name": "Savings",
                "name_el": "Αποταμιεύσεις",
                "iban_masked": "",
                "balance_cents": bal["sav"],
            }
        )
    if state["holdings"]:
        rows.append(
            {
                "id": "inv",
                "kind": "investment",
                "name": "Investments",
                "name_el": "Επενδύσεις",
                "iban_masked": "",
                "balance_cents": bal["inv"],
            }
        )
    return rows


def active_subs(state: dict, sc: PersonalScenario | None = None) -> list[tuple[Any, int]]:
    """(subscription, current monthly price) for subscriptions not cancelled."""
    return [
        (s, state["sub_price"].get(s.key, s.monthly_cents))
        for s in (sc.subscriptions if sc else SUBSCRIPTIONS)
        if s.key not in state["cancelled"]
    ]


def _on_day(month: date, dom: int) -> date:
    return min(month.replace(day=1) + timedelta(days=dom - 1), month_end(month))


def upcoming(
    today: date, state: dict, days: int = 30, sc: PersonalScenario | None = None
) -> list[dict]:
    """Scheduled payments (and the salary) in the next `days` days, soonest first."""
    if sc is not None and not sc.demo:
        return _with_loans(_upcoming_detected(sc, state, days), today, state, days)
    end = today + timedelta(days=days)
    items: list[tuple[date, str, str, int]] = []
    for back in (0, -1, -2):
        m = month_start(today, back)
        items += [
            (_on_day(m, 1), "Rent", "Ενοίκιο", -85_000),
            (_on_day(m, 8), "CYTA broadband", "CYTA internet", -4_500),
            (_on_day(m, 11), "Epic mobile", "Epic κινητό", -2_000),
            (_on_day(m, 20), "Health plan", "Ασφάλεια υγείας", -5_800),
            (_on_day(m, 25), "Salary from Maria's Bakery", "Μισθός από Maria's Bakery", 260_000),
        ]
        if m.month % 2 == 0:
            items.append(
                (_on_day(m, 18), "EAC electricity (est.)", "ΑΗΚ ρεύμα (εκτίμηση)", -12_000)
            )
        for s, price in active_subs(state):
            items.append((_on_day(m, s.day), s.merchant, s.merchant, -price))
    # The card statement is paid from the current account on the 5th.
    card_day = _on_day(month_start(today, -1 if today.day >= 5 else 0), 5)
    items.append((card_day, "Visa card repayment", "Αποπληρωμή κάρτας Visa", CARD_BALANCE))
    rows = [
        {"date": d.isoformat(), "label": en, "label_el": el, "amount_cents": c}
        for d, en, el, c in sorted(items, key=lambda i: (i[0], i[1]))
        if today < d <= end
    ]
    return _with_loans(rows, today, state, days)


def _with_loans(rows: list[dict], today: date, state: dict, days: int) -> list[dict]:
    """Repayments of Bank of Cyprus loans the person accepted in Pyxis (app/loans), if any."""
    end = today + timedelta(days=days)
    extra = []
    for loan in state.get("loans", []):
        first = date.fromisoformat(loan["first_date"])
        for n in range(int(loan["term_months"])):
            m = first.month - 1 + n
            d = date(first.year + m // 12, m % 12 + 1, 1)
            d = min(d.replace(day=1) + timedelta(days=first.day - 1), month_end(d))
            if today < d <= end:
                extra.append({"date": d.isoformat(), "label": loan["label"],
                              "label_el": loan["label_el"], "amount_cents": -loan["monthly_cents"]})  # fmt: skip
    if not extra:
        return rows
    return sorted(rows + extra, key=lambda r: (r["date"], r["label"]))


def _upcoming_detected(sc: PersonalScenario, state: dict, days: int) -> list[dict]:
    """Imported data: the next occurrences of every recurring payment the statement shows.
    Day-to-day spending (groceries, eating out...) stays in the monthly average instead."""
    today, end = sc.today, sc.today + timedelta(days=days)
    live = {s.key: price for s, price in active_subs(state, sc)}
    subs = {s.key for s in sc.subscriptions}
    items: list[tuple[date, str, int]] = []
    for r in sc.recurring:
        if r.category in VARIABLE:
            continue
        if r.key in subs:
            if r.key not in live:
                continue  # cancelled in the app
            amount = -live[r.key]
        else:
            amount = r.amount_cents
        for d in r.next_dates(today, end):
            items.append((d, r.merchant, amount))
    return [
        {"date": d.isoformat(), "label": label, "label_el": label, "amount_cents": c}
        for d, label, c in sorted(items, key=lambda i: (i[0], i[1]))
    ]


def metrics(sc: PersonalScenario, state: dict) -> dict[str, int | float]:
    today = sc.today
    txs = transactions(sc, state)
    spend = _spend_by_month(txs)
    full = _months(sc)
    essentials = _avg(spend, full, ESSENTIAL)
    variable = _avg(spend, full, VARIABLE)
    bal = balances(state, sc)
    earmarked = sum(g["saved_cents"] for g in state["goals"])
    emergency = max(0, bal["sav"] - earmarked)
    scheduled_out = -sum(
        u["amount_cents"] for u in upcoming(today, state, sc=sc) if u["amount_cents"] < 0
    )
    needed_30d = scheduled_out + variable
    idle = max(0, (bal["cur"] - needed_30d) // ROUND_TO * ROUND_TO)
    topup_min = max(0, INVEST_MIN_EMERGENCY_MONTHS * essentials - emergency)
    investable = max(0, (bal["cur"] - needed_30d - topup_min) // ROUND_TO * ROUND_TO)
    incomes = _income_by_month(txs)
    avg_saved = round(
        sum(incomes.get(m, 0) - sum(spend.get(m, {}).values()) for m in full) / len(full)
    )
    return {
        "essentials": essentials,
        "variable": variable,
        "emergency": emergency,
        "emergency_target": EMERGENCY_TARGET_MONTHS * essentials,
        "scheduled_out": scheduled_out,
        "needed_30d": needed_30d,
        "idle": idle,
        "topup_min": topup_min,
        "investable": investable,
        "avg_saved": avg_saved,
    }


def round_up_estimate(sc: PersonalScenario) -> int:
    """Spare change from rounding last full month's card payments up to the next euro."""
    last = _months(sc)[0] if not sc.demo else _ym(month_start(sc.today, 1))
    total = 0
    for t in sc.transactions:
        if t.date.isoformat()[:7] != last or t.amount_cents >= 0:
            continue
        if t.category in ("transfers", "housing", "income"):
            continue  # bank transfers, not card payments
        cents = -t.amount_cents % 100
        total += 100 - cents if cents else 0
    return total


# ---- Goals ----------------------------------------------------------------------------
def months_until(today: date, target: date) -> int:
    """Whole months of saving left: contributions on each month from next month to the target."""
    return max(1, (target.year - today.year) * 12 + target.month - today.month)


def goal_out(today: date, g: dict, monthly_capacity: int) -> dict:
    target_date = date.fromisoformat(g["target_date"])
    left = max(0, g["target_cents"] - g["saved_cents"])
    needed = math.ceil(left / months_until(today, target_date)) if left else 0
    return {
        "id": g["id"],
        "name": g["name"],
        "target_cents": g["target_cents"],
        "saved_cents": g["saved_cents"],
        "target_date": g["target_date"],
        "monthly_needed_cents": needed,
        "on_track": needed <= monthly_capacity,
        # B1: the monthly standing order towards this goal, once the owner set one up
        "standing_order": g.get("standing_order"),
        # Big goals (app/personal/big_goals.py): a home or a car, with the price and the loan
        **({"big": g["big"], "name_el": g.get("name_el", g["name"])} if g.get("big") else {}),
        # The path to the goal (app/personal/goal_path.py): extra standing orders from step 2
        **({"path": g["path"]} if g.get("path") else {}),
    }


def goals(sc: PersonalScenario, state: dict, m: dict | None = None) -> list[dict]:
    m = m or metrics(sc, state)
    capacity = max(0, int(m["avg_saved"]))
    out = []
    for g in sorted(state["goals"], key=lambda g: (g["target_date"], g["id"])):
        row = goal_out(sc.today, g, capacity)
        capacity = max(0, capacity - row["monthly_needed_cents"])  # earlier goals come first
        out.append(row)
    return out


# ---- Subscriptions and suggestions ----------------------------------------------------
def subscriptions(state: dict, sc: PersonalScenario | None = None) -> list[dict]:
    rows = []
    for s, price in active_subs(state, sc):
        flag = s.flag
        if flag == "price_rise" and s.key in state["sub_price"]:
            flag = None  # already switched plan
        rows.append(
            {
                "merchant": s.merchant,
                "monthly_cents": price,
                "last_used_days_ago": s.last_used_days_ago,
                "flag": flag,
            }
        )
    return sorted(rows, key=lambda r: (r["flag"] is None, -r["monthly_cents"]))


def _sugg(
    id_: str,
    kind: str,
    saving: int,
    title: tuple[str, str],
    body: tuple[str, str],
    action: tuple[str, str],
    payload: dict,
) -> dict:
    return {
        "id": id_,
        "kind": kind,
        "title": title[0],
        "title_el": title[1],
        "body": body[0],
        "body_el": body[1],
        "yearly_saving_cents": saving,
        "action_label": action[0],
        "action_label_el": action[1],
        "status": "proposed",
        "payload": payload,
    }


def _el_num(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def candidates(sc: PersonalScenario, state: dict, m: dict | None = None) -> list[dict]:
    """Suggestions that apply to the data right now (ignoring decisions already taken)."""
    m = m or metrics(sc, state)
    if not sc.demo:
        return _generic_candidates(sc, state, m)
    today = sc.today
    out: list[dict] = []
    live = {s.key: price for s, price in active_subs(state)}

    if "netflix-old" in live:
        price = live["netflix-old"]
        days = SUB_BY_KEY["netflix-old"].last_used_days_ago
        out.append(
            _sugg(
                "sub-netflix-dup",
                "cancel_subscription",
                price * 12,
                ("You pay for Netflix twice", "Πληρώνετε Netflix δύο φορές"),
                (
                    f"Two Netflix plans are billed to your card: {eur(1599)} and {eur(price)} a month. "
                    f"The {eur(price)} one hasn't been used for {days} days.",
                    f"Στην κάρτα σας χρεώνονται δύο συνδρομές Netflix: {eur(1599, 'el')} και "
                    f"{eur(price, 'el')} τον μήνα. Η συνδρομή των {eur(price, 'el')} δεν έχει "
                    f"χρησιμοποιηθεί εδώ και {days} ημέρες.",
                ),
                ("Cancel the old one", "Ακύρωση της παλιάς"),
                {"subscription": "netflix-old"},
            )
        )
    if "gym" in live:
        price = live["gym"]
        days = SUB_BY_KEY["gym"].last_used_days_ago
        out.append(
            _sugg(
                "sub-gym-unused",
                "cancel_subscription",
                price * 12,
                ("Your gym membership is unused", "Δεν χρησιμοποιείτε το γυμναστήριο"),
                (
                    f"You pay Olympia Fitness {eur(price)} a month, but your last visit was {days} days "
                    f"ago. Cancel it, or go this week and keep it.",
                    f"Πληρώνετε στο Olympia Fitness {eur(price, 'el')} τον μήνα, αλλά η τελευταία σας "
                    f"επίσκεψη ήταν πριν από {days} ημέρες. Ακυρώστε τη συνδρομή ή πηγαίνετε αυτή την "
                    f"εβδομάδα και κρατήστε την.",
                ),
                ("Cancel membership", "Ακύρωση συνδρομής"),
                {"subscription": "gym"},
            )
        )
    if "disney" in live and "disney" not in state["sub_price"]:
        s = SUB_BY_KEY["disney"]
        price = live["disney"]
        out.append(
            _sugg(
                "sub-disney-plan",
                "switch_plan",
                (price - DISNEY_ADS_CENTS) * 12,
                (
                    "Disney+ went up by " + eur(price - (s.previous_cents or price)),
                    "Το Disney+ ακρίβυνε κατά " + eur(price - (s.previous_cents or price), "el"),
                ),
                (
                    f"Disney+ now costs {eur(price)} a month (it was {eur(s.previous_cents or price)}). "
                    f"The plan with ads is {eur(DISNEY_ADS_CENTS)}.",
                    f"Το Disney+ κοστίζει πλέον {eur(price, 'el')} τον μήνα (από "
                    f"{eur(s.previous_cents or price, 'el')}). Το πακέτο με διαφημίσεις κοστίζει "
                    f"{eur(DISNEY_ADS_CENTS, 'el')}.",
                ),
                ("Switch to the plan with ads", "Αλλαγή στο πακέτο με διαφημίσεις"),
                {"subscription": "disney", "new_monthly_cents": DISNEY_ADS_CENTS},
            )
        )

    out += _idle_cash(m)
    out += _round_up(sc, state)

    spend = _spend_by_month(transactions(sc, state))
    this_m, last_m = _ym(today), _ym(month_start(today, 1))
    now = spend.get(this_m, {}).get("eating_out", 0)
    before = spend.get(last_m, {}).get("eating_out", 0)
    budget = state["budgets"].get("eating_out", DEFAULT_BUDGETS.get("eating_out", 0))
    if before and now > before * 1.3 and not budget and now > EATING_OUT_BUDGET_CENTS:
        up = round((now - before) * 100 / before)
        cap = EATING_OUT_BUDGET_CENTS
        out.append(
            _sugg(
                "budget-eating-out",
                "budget",
                (now - cap) * 12,
                (
                    f"Eating out is up {up}% this month",
                    f"Το φαγητό έξω αυξήθηκε {up}% αυτόν τον μήνα",
                ),
                (
                    f"You've spent {eur(now)} on Wolt, Foody, cafés and tavernas this month, against "
                    f"{eur(before)} last month. A {eur(cap)} monthly budget keeps the treats and saves "
                    f"the rest. We'll warn you when you reach 80%.",
                    f"Ξοδέψατε {eur(now, 'el')} σε Wolt, Foody, καφετέριες και ταβέρνες αυτόν τον μήνα, "
                    f"έναντι {eur(before, 'el')} τον προηγούμενο. Ένας μηνιαίος προϋπολογισμός "
                    f"{eur(cap, 'el')} κρατά τις μικρές απολαύσεις και εξοικονομεί τα υπόλοιπα. Θα σας "
                    f"ειδοποιήσουμε όταν φτάσετε στο 80%.",
                ),
                (f"Set a {eur(cap)} budget", f"Ορισμός προϋπολογισμού {eur(cap, 'el')}"),
                {"category": "eating_out", "budget_cents": cap},
            )
        )
    return out


def _idle_cash(m: dict) -> list[dict]:
    out: list[dict] = []
    idle = int(m["idle"])
    if idle >= MIN_IDLE_CENTS:
        months_now = m["emergency"] / m["essentials"] if m["essentials"] else 0
        months_after = (m["emergency"] + idle) / m["essentials"] if m["essentials"] else 0
        interest = round(idle * SAVINGS_RATE_PCT / 100)
        rate = f"{SAVINGS_RATE_PCT:.1f}%"
        out.append(
            _sugg(
                "move-idle-cash",
                "move_idle_cash",
                interest,
                (
                    f"{eur(idle)} is sitting idle in your current account",
                    f"{eur(idle, 'el')} μένουν αδρανή στον τρεχούμενο λογαριασμό",
                ),
                (
                    f"After the next 30 days of bills and spending ({eur(int(m['needed_30d']))}) you have "
                    f"{eur(idle)} spare. In savings at {rate} it earns about {eur(interest)} a year, and "
                    f"your emergency fund grows from {months_now:.1f} to {months_after:.1f} months.",
                    f"Μετά τους λογαριασμούς και τα έξοδα των επόμενων 30 ημερών "
                    f"({eur(int(m['needed_30d']), 'el')}) σας περισσεύουν {eur(idle, 'el')}. Στον "
                    f"αποταμιευτικό με {rate.replace('.', ',')} αποδίδουν περίπου {eur(interest, 'el')} "
                    f"τον χρόνο και το αποθεματικό έκτακτης ανάγκης μεγαλώνει από "
                    f"{_el_num(months_now)} σε {_el_num(months_after)} μήνες.",
                ),
                (f"Move {eur(idle)} to savings", f"Μεταφορά {eur(idle, 'el')} στις αποταμιεύσεις"),
                {"amount_cents": idle},
            )
        )
    return out


def _round_up(sc: PersonalScenario, state: dict) -> list[dict]:
    out: list[dict] = []
    if not state["round_up"]:
        monthly = round_up_estimate(sc)
        out.append(
            _sugg(
                "round-up",
                "round_up",
                monthly * 12,
                ("Save your spare change", "Αποταμιεύστε τα ψιλά σας"),
                (
                    f"Round every card payment up to the next euro and move the difference to savings. "
                    f"Last month that would have been {eur(monthly)}, without noticing.",
                    f"Στρογγυλοποιήστε κάθε πληρωμή με κάρτα στο επόμενο ευρώ και μεταφέρετε τη διαφορά "
                    f"στις αποταμιεύσεις. Τον περασμένο μήνα θα ήταν {eur(monthly, 'el')}, χωρίς να "
                    f"το καταλάβετε.",
                ),
                ("Turn on round-ups", "Ενεργοποίηση στρογγυλοποίησης"),
                {"monthly_estimate_cents": monthly},
            )
        )
    return out


TREND_UP = 1.3  # a category is "trending up" at 30% above its earlier average...
TREND_MIN_CENTS = 3_000  # ...and at least €30 more
MIN_ROUND_UP_CENTS = 300
_GYM = re.compile(r"gym|fitness|pilates|crossfit|yoga|club|γυμναστ", re.IGNORECASE)


def _generic_candidates(sc: PersonalScenario, state: dict, m: dict) -> list[dict]:
    """Suggestions from an imported statement: the same kinds as the demo, worded for anyone."""
    out: list[dict] = []
    live = {s.key: price for s, price in active_subs(state, sc)}
    for s in sc.subscriptions:
        if s.key not in live:
            continue
        price = live[s.key]
        if s.flag == "duplicate":
            out.append(
                _sugg(
                    f"sub-dup-{s.key}",
                    "cancel_subscription",
                    price * 12,
                    (f"You pay for {s.merchant} twice", f"Πληρώνετε {s.merchant} δύο φορές"),
                    (
                        f"Your statement shows two {s.merchant} charges every month. This one is "
                        f"{eur(price)} a month: if it's an old plan, cancel it.",
                        f"Η κίνηση του λογαριασμού σας δείχνει δύο χρεώσεις {s.merchant} κάθε μήνα. "
                        f"Αυτή είναι {eur(price, 'el')} τον μήνα: αν είναι παλιό πακέτο, ακυρώστε το.",
                    ),
                    ("Cancel this one", "Ακύρωση αυτής"),
                    {"subscription": s.key},
                )
            )
        elif s.flag == "price_rise" and s.previous_cents:
            rise = price - s.previous_cents
            out.append(
                _sugg(
                    f"sub-rise-{s.key}",
                    "cancel_subscription",
                    price * 12,
                    (
                        f"{s.merchant} went up by {eur(rise)}",
                        f"Το {s.merchant} ακρίβυνε κατά {eur(rise, 'el')}",
                    ),
                    (
                        f"{s.merchant} now costs {eur(price)} a month (it was "
                        f"{eur(s.previous_cents)}), {eur(price * 12)} a year. Still worth it? "
                        f"If not, cancel it.",
                        f"Το {s.merchant} κοστίζει πλέον {eur(price, 'el')} τον μήνα (από "
                        f"{eur(s.previous_cents, 'el')}), {eur(price * 12, 'el')} τον χρόνο. Αξίζει "
                        f"ακόμα; Αν όχι, ακυρώστε το.",
                    ),
                    ("Cancel it", "Ακύρωση"),
                    {"subscription": s.key},
                )
            )
        elif _GYM.search(s.merchant) and price >= 2_000:
            out.append(
                _sugg(
                    f"sub-check-{s.key}",
                    "cancel_subscription",
                    price * 12,
                    ("Still going to the gym?", "Πηγαίνετε ακόμα στο γυμναστήριο;"),
                    (
                        f"{s.merchant} costs {eur(price)} a month, {eur(price * 12)} a year. Your "
                        f"statement can't show visits: if you haven't been lately, cancel it.",
                        f"Το {s.merchant} κοστίζει {eur(price, 'el')} τον μήνα, "
                        f"{eur(price * 12, 'el')} τον χρόνο. Η κίνηση του λογαριασμού δεν δείχνει "
                        f"επισκέψεις: αν δεν έχετε πάει πρόσφατα, ακυρώστε τη συνδρομή.",
                    ),
                    ("Cancel membership", "Ακύρωση συνδρομής"),
                    {"subscription": s.key},
                )
            )

    # Categories trending up: the latest full month against the full months before it.
    months = _months(sc)
    if len(months) >= 2:
        spend = _spend_by_month(transactions(sc, state))
        recent, earlier = months[0], months[1:]
        for cat in VARIABLE:
            if cat in state["budgets"]:
                continue
            now = spend.get(recent, {}).get(cat, 0)
            avg = round(sum(spend.get(mm, {}).get(cat, 0) for mm in earlier) / len(earlier))
            if not avg or now < avg * TREND_UP or now - avg < TREND_MIN_CENTS:
                continue
            cap = max(1_000, avg // 1_000 * 1_000)  # the earlier average, to €10
            up = round((now - avg) * 100 / avg)
            label, label_el = CATEGORIES[cat]
            out.append(
                _sugg(
                    f"budget-{cat}",
                    "budget",
                    (now - cap) * 12,
                    (
                        f"{label} is up {up}% last month",
                        f"{label_el}: αύξηση {up}% τον προηγούμενο μήνα",
                    ),
                    (
                        f"You spent {eur(now)} on {label.lower()} last month, against an average of "
                        f"{eur(avg)} before. A {eur(cap)} monthly budget brings it back; we'll warn "
                        f"you at 80%.",
                        f"Ξοδέψατε {eur(now, 'el')} για {label_el.lower()} τον προηγούμενο μήνα, "
                        f"έναντι μέσου όρου {eur(avg, 'el')} πριν. Ένας μηνιαίος προϋπολογισμός "
                        f"{eur(cap, 'el')} το επαναφέρει· θα σας ειδοποιήσουμε στο 80%.",
                    ),
                    (f"Set a {eur(cap)} budget", f"Ορισμός προϋπολογισμού {eur(cap, 'el')}"),
                    {"category": cat, "budget_cents": cap},
                )
            )

    out += _idle_cash(m)
    if round_up_estimate(sc) >= MIN_ROUND_UP_CENTS:
        out += _round_up(sc, state)
    return out


def suggestions(sc: PersonalScenario, state: dict, m: dict | None = None) -> list[dict]:
    """Open suggestions (biggest yearly saving first), then decided ones (as decided)."""
    decided = state["decided"]
    live = [s for s in candidates(sc, state, m) if s["id"] not in decided]
    live.sort(key=lambda s: -s["yearly_saving_cents"])
    return live + list(decided.values())


def public(s: dict) -> dict:
    return {k: v for k, v in s.items() if k != "payload"}


# ---- Pages ----------------------------------------------------------------------------
def overview(sc: PersonalScenario, state: dict) -> dict:
    today = sc.today
    txs = transactions(sc, state)
    spend = _spend_by_month(txs)
    income = _income_by_month(txs)
    this_m, last_m = _ym(today), _ym(month_start(today, 1))
    accts = accounts(state, sc)

    month_spent = sum(spend.get(this_m, {}).values())
    month_income = income.get(this_m, 0)
    saved = month_income - month_spent
    budgets = sc.default_budgets | state["budgets"]
    cats = []
    for key in set(spend.get(this_m, {})) | set(spend.get(last_m, {})):
        label, label_el = CATEGORIES[key]
        cats.append(
            {
                "key": key,
                "label": label,
                "label_el": label_el,
                "spent_cents": spend.get(this_m, {}).get(key, 0),
                "budget_cents": budgets.get(key, 0),
                "last_month_cents": spend.get(last_m, {}).get(key, 0),
            }
        )
    cats.sort(key=lambda c: (-c["spent_cents"], -c["last_month_cents"], c["key"]))

    history = []
    for back in range(5, -1, -1):
        ym = _ym(month_start(today, back))
        history.append(
            {
                "month": ym,
                "income_cents": income.get(ym, 0),
                "spent_cents": sum(spend.get(ym, {}).values()),
            }
        )

    m = metrics(sc, state)
    insights = [
        {
            "id": s["id"],
            "title": s["title"],
            "title_el": s["title_el"],
            "yearly_saving_cents": s["yearly_saving_cents"],
            "href": "/personal/save",
        }
        for s in suggestions(sc, state, m)
        if s["status"] == "proposed"
    ][:3]

    out = {
        "person": sc.person,
        "as_of": today.isoformat(),
        "net_worth_cents": sum(a["balance_cents"] for a in accts),
        "accounts": accts,
        "month": {
            "label": this_m,
            "income_cents": month_income,
            "spent_cents": month_spent,
            "saved_cents": saved,
            "savings_rate_pct": round(saved * 100 / month_income) if month_income else 0,
            "days_left": (month_end(today) - today).days,
        },
        "categories": cats,
        "history": history,
        "upcoming": upcoming(today, state, sc=sc),
        "insights": insights,
    }
    if not sc.demo:
        out["source"] = "import"
        out["data_until"] = sc.data_until.isoformat() if sc.data_until else None
    return out


def savings(sc: PersonalScenario, state: dict) -> dict:
    m = metrics(sc, state)
    ess = int(m["essentials"])
    return {
        "emergency_fund": {
            "target_cents": int(m["emergency_target"]),
            "current_cents": int(m["emergency"]),
            "months_covered": round(m["emergency"] / ess, 1) if ess else 0.0,
            "target_months": EMERGENCY_TARGET_MONTHS,
        },
        "goals": goals(sc, state, m),
        "subscriptions": subscriptions(state, sc),
        "suggestions": [public(s) for s in suggestions(sc, state, m)],
        "round_up": {
            "enabled": bool(state["round_up"]),
            "monthly_estimate_cents": round_up_estimate(sc),
        },
    }


# ---- Investing ------------------------------------------------------------------------
ASSET_RETURN = {"cash": 2.0, "bonds": 3.2, "equities": 6.5}  # illustrative long-run returns
ASSET_LABEL = {
    "cash": ("Deposits", "Καταθέσεις"),
    "bonds": ("Bonds", "Ομόλογα"),
    "equities": ("Equities", "Μετοχές"),
}
ALLOCATION = {
    "cautious": {"cash": 30, "bonds": 50, "equities": 20},
    "balanced": {"cash": 10, "bonds": 40, "equities": 50},
    "growth": {"cash": 5, "bonds": 15, "equities": 80},
}
# Which product risk levels (1 = safest, 5 = riskiest) suit each profile.
FITS = {"cautious": (1, 2), "balanced": (2, 4), "growth": (3, 5)}

PRODUCTS: list[dict] = [
    {
        "id": "boc-fd-6",
        "name": "6-month fixed deposit",
        "name_el": "Προθεσμιακή κατάθεση 6 μηνών",
        "provider": "Bank of Cyprus",
        "kind": "deposit",
        "risk": 1,
        "expected_return_pct": 2.0,
        "min_cents": 100_000,
        "liquidity": "6 months",
        "liquidity_el": "6 μήνες",
        "description": "A fixed rate for 6 months. Deposits are protected up to €100,000.",
        "description_el": "Σταθερό επιτόκιο για 6 μήνες. Οι καταθέσεις προστατεύονται έως "
        "100.000 €.",
    },
    {
        "id": "boc-fd-12",
        "name": "12-month fixed deposit",
        "name_el": "Προθεσμιακή κατάθεση 12 μηνών",
        "provider": "Bank of Cyprus",
        "kind": "deposit",
        "risk": 1,
        "expected_return_pct": 2.5,
        "min_cents": 100_000,
        "liquidity": "12 months",
        "liquidity_el": "12 μήνες",
        "description": "A higher fixed rate for locking the money away for a year. Deposits are "
        "protected up to €100,000.",
        "description_el": "Υψηλότερο σταθερό επιτόκιο για δέσμευση των χρημάτων για έναν χρόνο. "
        "Οι καταθέσεις προστατεύονται έως 100.000 €.",
    },
    {
        "id": "cy-savings-bond",
        "name": "Cyprus Government savings bond",
        "name_el": "Ομόλογο αποταμίευσης Κυπριακής Δημοκρατίας",
        "provider": "Republic of Cyprus",
        "kind": "bond",
        "risk": 1,
        "expected_return_pct": 3.0,
        "min_cents": 50_000,
        "liquidity": "3 years (early redemption allowed)",
        "liquidity_el": "3 χρόνια (επιτρέπεται πρόωρη εξαγορά)",
        "description": "Issued by the state for individuals, with the rate rising each year you "
        "hold it.",
        "description_el": "Εκδίδεται από το κράτος για ιδιώτες, με επιτόκιο που αυξάνεται κάθε "
        "χρόνο που το κρατάτε.",
    },
    {
        "id": "euro-bond-etf",
        "name": "Euro government bond ETF",
        "name_el": "ETF κρατικών ομολόγων ευρωζώνης",
        "provider": "UCITS index fund",
        "kind": "etf",
        "risk": 2,
        "expected_return_pct": 3.2,
        "min_cents": 10_000,
        "liquidity": "2–3 days",
        "liquidity_el": "2–3 ημέρες",
        "description": "A low-cost fund holding bonds of eurozone governments. Its price moves a "
        "little with interest rates.",
        "description_el": "Ένα χαμηλού κόστους αμοιβαίο που κατέχει ομόλογα κρατών της ευρωζώνης. "
        "Η τιμή του κινείται λίγο με τα επιτόκια.",
    },
    {
        "id": "balanced-fund",
        "name": "Balanced fund",
        "name_el": "Μικτό αμοιβαίο κεφάλαιο",
        "provider": "UCITS multi-asset fund",
        "kind": "fund",
        "risk": 3,
        "expected_return_pct": 4.5,
        "min_cents": 50_000,
        "liquidity": "3–5 days",
        "liquidity_el": "3–5 ημέρες",
        "description": "Roughly half shares, half bonds, rebalanced for you by the fund manager.",
        "description_el": "Περίπου μισές μετοχές και μισά ομόλογα, με αναπροσαρμογή από τον "
        "διαχειριστή του κεφαλαίου.",
    },
    {
        "id": "global-equity-etf",
        "name": "Global equity index ETF",
        "name_el": "ETF παγκόσμιου μετοχικού δείκτη",
        "provider": "UCITS index fund",
        "kind": "etf",
        "risk": 4,
        "expected_return_pct": 6.5,
        "min_cents": 10_000,
        "liquidity": "2–3 days",
        "liquidity_el": "2–3 ημέρες",
        "description": "Thousands of companies worldwide in one low-cost fund. Best for 5+ years; "
        "it can fall 20–30% in a bad year.",
        "description_el": "Χιλιάδες εταιρείες παγκοσμίως σε ένα χαμηλού κόστους αμοιβαίο. Ιδανικό "
        "για 5+ χρόνια· μπορεί να πέσει 20–30% σε μια κακή χρονιά.",
    },
]
PRODUCT_BY_ID = {p["id"]: p for p in PRODUCTS}


def expected_return(risk: str) -> float:
    alloc = ALLOCATION[risk]
    return round(sum(alloc[k] * ASSET_RETURN[k] for k in alloc) / 100, 1)


def fits(product: dict, risk: str, horizon_years: int) -> bool:
    lo, hi = FITS[risk]
    if horizon_years < 3:
        hi = min(hi, 2)  # short horizon: nothing that can drop much
        lo = 1
    return lo <= product["risk"] <= hi


def projection(start_cents: int, monthly_cents: int, years: int, rate_pct: float) -> list[dict]:
    """Year 0..years: the same money left in cash (at CASH_RATE_PCT) vs invested (rate_pct)."""

    def grow(rate: float) -> list[int]:
        r = rate / 100 / 12
        bal = float(start_cents)
        out = [round(bal)]
        for _ in range(years):
            for _ in range(12):
                bal = bal * (1 + r) + monthly_cents
            out.append(round(bal))
        return out

    cash, inv = grow(CASH_RATE_PCT), grow(rate_pct)
    return [{"year": y, "cash_cents": cash[y], "invested_cents": inv[y]} for y in range(years + 1)]


def invest(sc: PersonalScenario, state: dict) -> dict:
    m = metrics(sc, state)
    prof = state["profile"]
    risk, horizon = prof["risk"], int(prof["horizon_years"])
    rate = expected_return(risk)
    held = sum(h["amount_cents"] for h in state["holdings"])
    return {
        "investable_cents": int(m["investable"]),
        "investable_breakdown": {
            "current_cents": balances(state, sc)["cur"],
            "next_30_days_cents": int(m["needed_30d"]),
            "emergency_topup_cents": int(m["topup_min"]),
        },
        "profile": {"risk": risk, "horizon_years": horizon, "monthly_cents": prof["monthly_cents"]},
        "allocation": [
            {"key": k, "label": ASSET_LABEL[k][0], "label_el": ASSET_LABEL[k][1], "pct": p}
            for k, p in ALLOCATION[risk].items()
        ],
        "expected_return_pct": rate,
        "projection": projection(int(m["investable"]) + held, prof["monthly_cents"], horizon, rate),
        "products": [p | {"fits": fits(p, risk, horizon)} for p in PRODUCTS],
        "holdings": [dict(h) for h in state["holdings"]],
        "disclaimer": DISCLAIMER,
        "disclaimer_el": DISCLAIMER_EL,
    }


# ---- Mutations (return text for the audit log) ----------------------------------------
class PersonalError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _transfer(state: dict, today: date, cents: int, to: str, label: str) -> None:
    """Move money from the current account to `to` ("sav" or "inv") and log a transfer."""
    state["moves"]["cur"] = state["moves"].get("cur", 0) - cents
    if to == "sav":
        state["moves"]["sav"] = state["moves"].get("sav", 0) + cents
    n = len(state["extra_tx"]) + 1
    state["extra_tx"].append(
        {
            "id": f"px{n}",
            "date": today.isoformat(),
            "merchant": label,
            "category": "transfers",
            "amount_cents": -cents,
        }
    )


def _need_cash(state: dict, cents: int, sc: PersonalScenario | None = None) -> None:
    have = balances(state, sc)["cur"]
    if cents > have:
        raise PersonalError(400, f"Not enough in your current account ({eur(have)} available)")


def approve(sc: PersonalScenario, state: dict, sid: str) -> tuple[dict, str, str]:
    """Apply a suggestion. Returns (the decided suggestion, summary EN, summary EL)."""
    if sid in state["decided"]:
        raise PersonalError(409, f"Already {state['decided'][sid]['status']}")
    s = next((c for c in candidates(sc, state) if c["id"] == sid), None)
    if s is None:
        raise PersonalError(404, "Suggestion not found")
    p, kind = s["payload"], s["kind"]
    if kind == "cancel_subscription":
        state["cancelled"].append(p["subscription"])
        merchant = sc.sub_by_key[p["subscription"]].merchant
        en, el = f"Cancelled {merchant} subscription", f"Ακύρωση συνδρομής {merchant}"
    elif kind == "switch_plan":
        state["sub_price"][p["subscription"]] = p["new_monthly_cents"]
        merchant = sc.sub_by_key[p["subscription"]].merchant
        en = f"Switched {merchant} to the {eur(p['new_monthly_cents'])} plan"
        el = f"Αλλαγή {merchant} στο πακέτο των {eur(p['new_monthly_cents'], 'el')}"
    elif kind == "move_idle_cash":
        cents = p["amount_cents"]
        _need_cash(state, cents, sc)
        _transfer(state, sc.today, cents, "sav", "Transfer to savings · Pyxis")
        en = f"Moved {eur(cents)} from current account to savings"
        el = f"Μεταφορά {eur(cents, 'el')} από τον τρεχούμενο στον αποταμιευτικό"
    elif kind == "round_up":
        state["round_up"] = True
        en, el = "Turned on round-ups to savings", "Ενεργοποίηση στρογγυλοποίησης προς αποταμίευση"
    elif kind == "budget":
        state["budgets"][p["category"]] = p["budget_cents"]
        label, label_el = CATEGORIES[p["category"]]
        en = f"Set a {eur(p['budget_cents'])} monthly budget for {label.lower()}"
        el = f"Μηνιαίος προϋπολογισμός {eur(p['budget_cents'], 'el')} για {label_el.lower()}"
    else:  # pragma: no cover - every kind is handled above
        raise PersonalError(400, "Unknown suggestion")
    snap = public(s) | {"status": "approved"}
    state["decided"][sid] = snap
    return snap, en, el


def dismiss(sc: PersonalScenario, state: dict, sid: str) -> dict:
    if sid in state["decided"]:
        raise PersonalError(409, f"Already {state['decided'][sid]['status']}")
    s = next((c for c in candidates(sc, state) if c["id"] == sid), None)
    if s is None:
        raise PersonalError(404, "Suggestion not found")
    snap = public(s) | {"status": "dismissed"}
    state["decided"][sid] = snap
    return snap


MAX_GOALS = 20


def create_goal(sc: PersonalScenario, state: dict, name: str, target: int, on: date) -> dict:
    if on <= sc.today:
        raise PersonalError(422, "Pick a target date in the future")
    if len(state["goals"]) >= MAX_GOALS:
        raise PersonalError(409, f"You can have up to {MAX_GOALS} goals")
    g = {
        "id": state["next_goal_id"],
        "name": name,
        "target_cents": target,
        "saved_cents": 0,
        "target_date": on.isoformat(),
    }
    state["next_goal_id"] += 1
    state["goals"].append(g)
    return g


# ---- B1 standing orders and B2 household bills (docs/ideas.md) --------------------------
# Household bills in the upcoming list -> the BoC biller (codes from the live sandbox list)
# and the demo person's account number with that biller.
HOUSEHOLD_BILLERS = [
    ("eac", "19", "Electricity Authority", "7098765432"),
    ("cyta", "18", "CYTA", "2298765432"),
    ("epic", "21", "EPIC", "9912345678"),
]
BILL_WINDOW_DAYS = 30


def household_bills(sc: PersonalScenario, state: dict) -> list[dict]:
    """Electricity, phone and broadband bills due in the next 30 days, and whether they were
    paid through Bank of Cyprus."""
    out = []
    for row in upcoming(sc.today, state, BILL_WINDOW_DAYS, sc):
        label = row["label"].lower()
        match = next((b for b in HOUSEHOLD_BILLERS if b[0] in label), None)
        if match is None or row["amount_cents"] >= 0:
            continue
        _, code, biller, number = match
        bill_id = f"hh-{code}-{row['date']}"
        paid = state.get("bill_payments", {}).get(bill_id)
        out.append(
            {
                "bill_id": bill_id,
                "label": row["label"],
                "label_el": row["label_el"],
                "biller_code": code,
                "biller_name": biller,
                "bill_number": number,
                "amount_cents": -row["amount_cents"],
                "due_date": row["date"],
                "status": "paid" if paid else "due",
                "payment": paid,
            }
        )
    return out


def find_bill(sc: PersonalScenario, state: dict, bill_id: str) -> dict:
    bill = next((b for b in household_bills(sc, state) if b["bill_id"] == bill_id), None)
    if bill is None:
        raise PersonalError(404, "Bill not found")
    if bill["status"] == "paid":
        raise PersonalError(409, "This bill is already paid")
    return bill


def standing_order_plan(sc: PersonalScenario, g: dict, monthly_cents: int) -> dict:
    """Monthly from the 1st of next month until the goal's target month."""
    nxt = month_start(sc.today, -1)
    target = date.fromisoformat(g["target_date"])
    last = max(nxt, target.replace(day=1))
    return {
        "start_date": nxt.isoformat(),
        "last_date": last.isoformat(),
        "amount_cents": monthly_cents,
    }


def find_goal(state: dict, goal_id: int) -> dict:
    g = next((g for g in state["goals"] if g["id"] == goal_id), None)
    if g is None:
        raise PersonalError(404, "Goal not found")
    return g


def contribute(sc: PersonalScenario, state: dict, goal_id: int, cents: int) -> dict:
    g = find_goal(state, goal_id)
    _need_cash(state, cents, sc)
    _transfer(state, sc.today, cents, "sav", f"Transfer to savings · {g['name']}")
    g["saved_cents"] += cents
    return g


def delete_goal(state: dict, goal_id: int) -> dict:
    g = find_goal(state, goal_id)
    state["goals"].remove(g)  # its money stays in savings (back in the emergency fund)
    return g


def place_order(sc: PersonalScenario, state: dict, product_id: str, cents: int) -> dict:
    product = PRODUCT_BY_ID.get(product_id)
    if product is None:
        raise PersonalError(404, "Product not found")
    if cents < product["min_cents"]:
        raise PersonalError(
            422, f"The minimum for {product['name']} is {eur(product['min_cents'])}"
        )
    _need_cash(state, cents, sc)
    _transfer(state, sc.today, cents, "inv", f"Investment · {product['name']}")
    held = next((h for h in state["holdings"] if h["product_id"] == product_id), None)
    if held:
        held["amount_cents"] += cents
    else:
        state["holdings"].append(
            {"product_id": product_id, "amount_cents": cents, "since": sc.today.isoformat()}
        )
    return product


def scenario(today: date) -> PersonalScenario:
    """The personal data: an imported statement when the personal source is `import`
    (app/personal/imported.py, dated today), else the demo person pinned to `today`."""
    from app.personal.imported import load_imported

    imported = load_imported()
    return imported if imported is not None else build(today)
