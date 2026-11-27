"""Rules engine: intent → tools → a short plain-text reply in the user's language.

Free, offline and deterministic: the default engine, and the fallback for the Claude engine.
Every reply quotes the numbers the tools returned; money is formatted per locale (€4,607 / 4.607 €).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.agents.text import MONTHS_EL, MONTHS_EN, day, eur
from app.assistant import jcc_tool, jinius_answers, loan_answers, opportunity_answers, tools
from app.assistant.intents import (
    BUSINESS_INTENTS,
    PERSONAL_INTENTS,
    Intent,
    detect,
    horizon_end,
)
from app.assistant.tools import Ctx, ToolResult
from app.integrations.jinius.base import InvoiceStatus
from app.offers import engine as offers_engine
from app.personal import engine as personal

# Greek month names in the accusative ("τον Ιανουάριο").
MONTHS_EL_ACC = [
    "Ιανουάριο", "Φεβρουάριο", "Μάρτιο", "Απρίλιο", "Μάιο", "Ιούνιο", "Ιούλιο", "Αύγουστο",
    "Σεπτέμβριο", "Οκτώβριο", "Νοέμβριο", "Δεκέμβριο",
]  # fmt: skip
# Intents whose slots a short follow-up ("and in March?", "what about €5,000?") can refine.
REFINABLE = ("afford", "p_afford", "what_if", "p_goal_create", "p_invest", "p_category")


@dataclass
class Answer:
    intent: str
    reply: str
    cards: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)


# ---- Suggestion chips (each one is a phrasing the rules engine understands) ---------------
CHIPS: dict[str, tuple[str, str]] = {
    "lowest": ("What's my lowest point?", "Ποιο είναι το χαμηλότερο σημείο μου;"),
    "owes": ("Who owes me money?", "Ποιος μου χρωστάει;"),
    "gap": ("How do I close the gap?", "Πώς κλείνω το κενό;"),
    "oven": ("Can I afford a €3,000 oven in January?", "Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;"),
    "oven_split": ("What about in 3 payments?", "Και σε 3 δόσεις;"),
    "bills": ("What bills are due soon?", "Ποιοι λογαριασμοί λήγουν σύντομα;"),
    "vat": ("When is VAT due?", "Πότε πληρώνω ΦΠΑ;"),
    "financing": ("Tell me about financing", "Τι χρηματοδότηση μπορώ να πάρω;"),
    "grow": ("How can I grow?", "Πώς μπορώ να αναπτυχθώ;"),
    "brief": ("Show my weekly brief", "Η εβδομαδιαία ενημέρωση"),
    "overview": ("How am I doing?", "Πώς πάω;"),
    "approve_all": ("Approve all", "Έγκρινε όλα"),
    "what_if": ("What if I lose a €2,000 order in December?", "Τι γίνεται αν χάσω παραγγελία 2.000 € τον Δεκέμβριο;"),
    "p_spent": ("How much did I spend this month?", "Πόσα ξόδεψα αυτόν τον μήνα;"),
    "p_eating": ("How much did I spend on eating out?", "Πόσα ξόδεψα για φαγητό έξω;"),
    "p_save": ("How can I save money?", "Πού μπορώ να γλιτώσω;"),
    "p_safety": ("How is my safety net?", "Πώς είναι το αποθεματικό μου;"),
    "p_invest": ("How should I invest €1,000?", "Πώς να επενδύσω 1.000 ευρώ;"),
    "p_goal": ("Save €2,000 for a car by June", "Θέλω να μαζέψω 2.000 ευρώ για αυτοκίνητο μέχρι τον Ιούνιο"),
    "p_subs": ("Show my subscriptions", "Ποιες συνδρομές έχω;"),
    "p_goals": ("How are my goals?", "Πώς πάνε οι στόχοι μου;"),
    "p_overview": ("What's my net worth?", "Ποια είναι η καθαρή μου θέση;"),
    "to_personal": ("Switch to personal", "Πήγαινε στα προσωπικά"),
    "to_business": ("Switch to business", "Πήγαινε στην επιχείρηση"),
    "cut_costs": ("Where can I cut costs?", "Πού μπορώ να μειώσω κόστη;"),
    "cheaper_flour": ("Find cheaper flour", "Βρες φθηνότερο αλεύρι"),
    "oven_price": ("Best price for an oven", "Πού θα βρω φθηνότερο φούρνο;"),
    "p_cut_costs": ("Where can I cut costs?", "Πού μπορώ να μειώσω κόστη;"),
    "p_laptops": ("Compare laptops", "Σύγκρινε λάπτοπ"),
    "p_car_insurance": ("Find cheaper car insurance", "Βρες φθηνότερη ασφάλεια αυτοκινήτου"),
    "city_fees": ("What do I owe the municipality?", "Τι χρωστάω στον δήμο;"),
    "city_weather": ("Will the weather hit my sales?", "Θα επηρεάσει ο καιρός τις πωλήσεις;"),
    "next": ("What should I do next?", "Τι να κάνω τώρα;"),
}  # fmt: skip

FOLLOW_UPS: dict[str, list[str]] = {
    "overview": ["gap", "owes", "oven"],
    "lowest_point": ["gap", "financing", "bills"],
    "cash_today": ["lowest", "bills", "owes"],
    "receivables": ["gap", "lowest", "bills"],
    "payment_status": ["owes", "lowest", "gap"],
    "bills_due": ["owes", "lowest", "vat"],
    "vat": ["lowest", "bills", "gap"],
    "plan": ["approve_all", "financing", "oven"],
    "approve_all": ["next", "financing", "lowest"],
    "run_agents": ["gap", "approve_all", "lowest"],
    "afford": ["oven_split", "gap", "financing"],
    "what_if": ["lowest", "gap", "oven"],
    "financing": ["gap", "lowest", "grow"],
    "grow": ["next", "financing", "lowest"],
    "brief": ["gap", "owes", "bills"],
    "city_weather": ["lowest", "city_fees", "brief"],
    "p_overview": ["p_spent", "p_save", "p_invest"],
    "p_spending": ["p_eating", "p_save", "p_subs"],
    "p_category": ["p_spent", "p_save", "p_subs"],
    "p_subscriptions": ["p_save", "p_spent", "p_safety"],
    "p_savings": ["p_safety", "p_goal", "p_invest"],
    "p_safety_net": ["p_save", "p_invest", "p_goals"],
    "p_goals": ["next", "p_goal", "p_save"],
    "p_invest": ["p_safety", "p_goal", "p_save"],
    "p_goal_create": ["p_goals", "p_save", "p_invest"],
    "p_afford": ["p_spent", "p_save", "p_safety"],
}
# Offers intents work on both sides: chips per workspace.
OFFERS_FOLLOW_UPS: dict[str, dict[str, list[str]]] = {
    "city_fees": {
        "business": ["bills", "vat", "lowest"],
        "personal": ["p_spent", "p_save", "p_subs"],
    },
    "offers_savings": {
        "business": ["oven_price", "bills", "lowest"],
        "personal": ["p_laptops", "p_save", "p_subs"],
    },
    "offers_search": {
        "business": ["cut_costs", "oven", "lowest"],
        "personal": ["p_cut_costs", "p_save", "p_spent"],
    },
}
DEFAULT_CHIPS = {
    "business": ["overview", "owes", "gap", "oven"],
    "personal": ["p_spent", "p_eating", "p_save", "p_invest"],
}


def chips(keys: list[str], lang: str) -> list[str]:
    return [CHIPS[k][1 if lang == "el" else 0] for k in keys if k in CHIPS]


# ---- Wording helpers --------------------------------------------------------------------
def _d(iso: str | date, lang: str) -> str:
    return day(iso if isinstance(iso, date) else date.fromisoformat(iso), lang)


def month_name(d: date, lang: str, case: str = "gen") -> str:
    if lang != "el":
        return MONTHS_EN[d.month - 1]
    return MONTHS_EL[d.month - 1] if case == "gen" else MONTHS_EL_ACC[d.month - 1]


def pct_text(value: float, lang: str) -> str:
    text = f"{value:g}%"
    return text.replace(".", ",") if lang == "el" else text


def join(items: list[str], lang: str) -> str:
    word = "και" if lang == "el" else "and"
    if not items:
        return ""
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


# ---- Follow-up resolution ------------------------------------------------------------------
def resolve(messages: list[dict], workspace: str, today: date, lang: str) -> Intent:
    """The intent of the last user message; a bare follow-up inherits the previous question."""
    users = [m["content"] for m in messages if m["role"] == "user"]
    current = detect(users[-1], workspace, today, lang)
    s = current.slots
    refinement = s.get("amount_cents") or s.get("when") or s.get("instalments")
    if current.name != "unknown" or not refinement:
        return current
    for text in reversed(users[:-1][-4:]):
        prev = detect(text, workspace, today, lang)
        if prev.name in REFINABLE:
            merged = dict(prev.slots)
            for k, v in s.items():
                if v:
                    merged[k] = v
            return Intent(prev.name, merged)
    return current


# ---- The engine --------------------------------------------------------------------------
async def answer(ctx: Ctx, messages: list[dict]) -> Answer:
    intent = resolve(messages, ctx.workspace, ctx.today, ctx.lang)
    blocked = _not_enabled(ctx, intent)
    handler = blocked or HANDLERS.get(intent.name, _unknown)
    a = await handler(ctx, intent)
    if not a.suggestions:
        keys = (
            OFFERS_FOLLOW_UPS.get(intent.name, {}).get(ctx.workspace)
            or FOLLOW_UPS.get(intent.name)
            or DEFAULT_CHIPS[ctx.workspace]
        )
        a.suggestions = chips(keys, ctx.lang)
    return a


# ---- Account type: business only, personal only, or both -------------------------------------
def _not_enabled(ctx: Ctx, it: Intent):
    """A handler for questions about the side this user doesn't have, else None."""
    if ctx.account_type == "both":
        return None
    other = "business" if ctx.account_type == "personal" else "personal"
    wants_other = (
        (it.name == "switch_workspace" and it.slots.get("target") == other)
        or (other == "business" and it.name in BUSINESS_INTENTS)
        or (other == "personal" and it.name in PERSONAL_INTENTS)
    )
    return _other_side if wants_other else None


async def _other_side(ctx: Ctx, it: Intent) -> Answer:
    if ctx.account_type == "personal":
        reply = ctx.t(
            "You only have a personal account here; you can add a business in Settings.",
            "Εδώ έχετε μόνο προσωπικό λογαριασμό· μπορείτε να προσθέσετε επιχείρηση από τις "
            "Ρυθμίσεις.",
        )
    else:
        reply = ctx.t(
            "You only have a business account here; you can add your personal money in Settings.",
            "Εδώ έχετε μόνο επαγγελματικό λογαριασμό· μπορείτε να προσθέσετε τα προσωπικά σας "
            "οικονομικά από τις Ρυθμίσεις.",
        )
    action = tools.nav(ctx.t("Open Settings", "Άνοιγμα ρυθμίσεων"), "/settings")
    keys = DEFAULT_CHIPS[ctx.workspace][:3]
    return Answer("not_enabled", reply, [], [action], chips(keys, ctx.lang))


def _ans(intent: str, reply: str, r: ToolResult | None = None, chip_keys=None, lang="en") -> Answer:
    return Answer(
        intent=intent,
        reply=reply,
        cards=r.cards if r else [],
        actions=r.actions if r else [],
        suggestions=chips(chip_keys, lang) if chip_keys else [],
    )


# ---- Business handlers ----------------------------------------------------------------------
async def _overview(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.forecast_summary(ctx, "overview")
    d, t, e = r.data, ctx.t, ctx.eur
    first = t(
        f"You have {e(d['cash_today_cents'])} in the bank today.",
        f"Σήμερα έχετε {e(d['cash_today_cents'])} στην τράπεζα.",
    )
    if d["gap_cents"]:
        neg = d["first_negative_date"]
        second = t(
            f"On the current plan you run short on {ctx.day(neg)}, and at the lowest point, "
            f"on {ctx.day(d['lowest_date'])}, you'd be {e(d['gap_cents'])} short.",
            f"Με το σημερινό πλάνο τα μετρητά τελειώνουν στις {ctx.day(neg)} και στο χαμηλότερο "
            f"σημείο, στις {ctx.day(d['lowest_date'])}, θα σας λείπουν {e(d['gap_cents'])}.",
        )
        third = (
            t(
                f"{d['open_proposals']} decisions are waiting for you to close the gap.",
                f"{d['open_proposals']} αποφάσεις περιμένουν την έγκρισή σας για να κλείσει το κενό.",
            )
            if d["open_proposals"]
            else t("Ask me how to close the gap.", "Ρωτήστε με πώς κλείνει το κενό.")
        )
    else:
        second = t(
            f"Your balance stays positive for the next 90 days; the lowest point is "
            f"{e(d['lowest_cents'])} on {ctx.day(d['lowest_date'])}.",
            f"Το υπόλοιπό σας μένει θετικό τις επόμενες 90 μέρες· το χαμηλότερο σημείο είναι "
            f"{e(d['lowest_cents'])} στις {ctx.day(d['lowest_date'])}.",
        )
        third = ""
    return _ans("overview", " ".join(x for x in (first, second, third) if x), r)


async def _lowest(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.forecast_summary(ctx, "lowest")
    d, t, e = r.data, ctx.t, ctx.eur
    if d["gap_cents"]:
        reply = t(
            f"Your lowest point is {e(d['lowest_cents'])} on {ctx.day(d['lowest_date'])}: "
            f"the balance first goes below zero on {ctx.day(d['first_negative_date'])}. "
            f"That's a gap of {e(d['gap_cents'])} to close.",
            f"Το χαμηλότερο σημείο σας είναι {e(d['lowest_cents'])} στις "
            f"{ctx.day(d['lowest_date'])}· το υπόλοιπο πέφτει κάτω από το μηδέν στις "
            f"{ctx.day(d['first_negative_date'])}. Είναι ένα κενό {e(d['gap_cents'])} που πρέπει "
            f"να κλείσει.",
        )
    else:
        reply = t(
            f"Your lowest point in the next 90 days is {e(d['lowest_cents'])} on "
            f"{ctx.day(d['lowest_date'])}, so you never go below zero.",
            f"Το χαμηλότερο σημείο τις επόμενες 90 μέρες είναι {e(d['lowest_cents'])} στις "
            f"{ctx.day(d['lowest_date'])}, άρα δεν πέφτετε ποτέ κάτω από το μηδέν.",
        )
    return _ans("lowest_point", reply, r)


async def _cash(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.forecast_summary(ctx, "cash")
    d, t, e = r.data, ctx.t, ctx.eur
    reply = t(
        f"You have {e(d['cash_today_cents'])} in your business account today. "
        f"By {ctx.day(d['horizon_end'])} the forecast ends at {e(d['closing_cents'])}.",
        f"Σήμερα έχετε {e(d['cash_today_cents'])} στον επαγγελματικό λογαριασμό. "
        f"Στις {ctx.day(d['horizon_end'])} η πρόβλεψη κλείνει στα {e(d['closing_cents'])}.",
    )
    return _ans("cash_today", reply, r)


async def _receivables(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.receivables(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    od = d["overdue"]
    if not od:
        reply = t(
            f"Nobody is late paying you. {e(d['not_due_cents'])} in invoices is still to come in.",
            f"Κανείς δεν καθυστερεί να σας πληρώσει. Αναμένονται ακόμα {e(d['not_due_cents'])} "
            f"από τιμολόγια.",
        )
        return _ans("receivables", reply, r)
    names_en = [
        f"{i['customer']} ({eur(i['amount_cents'])}, {i['days_overdue']} days late)" for i in od[:3]
    ]
    names_el = [
        f"{i['customer']} ({eur(i['amount_cents'], 'el')}, {i['days_overdue']} μέρες καθυστέρηση)"
        for i in od[:3]
    ]
    ready = sum(1 for i in od if i["reminder_proposal_id"])
    lead = t(
        f"{len(od)} customers owe you {e(d['overdue_total_cents'])} in overdue invoices: "
        f"{join(names_en, 'en')}.",
        f"{len(od)} πελάτες σας χρωστούν {e(d['overdue_total_cents'])} σε ληξιπρόθεσμα "
        f"τιμολόγια: {join(names_el, 'el')}.",
    )
    if len(od) == 1:
        lead = t(
            f"{od[0]['customer']} owes you {e(od[0]['amount_cents'])}, "
            f"{od[0]['days_overdue']} days late.",
            f"Ο πελάτης {od[0]['customer']} σας χρωστά {e(od[0]['amount_cents'])}, με "
            f"{od[0]['days_overdue']} μέρες καθυστέρηση.",
        )
    tail = (
        t(
            f"{ready} reminder{'s are' if ready > 1 else ' is'} ready: approve and Pyxis sends "
            f"{'them' if ready > 1 else 'it'} with a pay link.",
            f"{'Είναι έτοιμες' if ready > 1 else 'Είναι έτοιμη'} {ready} "
            f"{'υπενθυμίσεις' if ready > 1 else 'υπενθύμιση'}: εγκρίνετε και η Pyxis τις στέλνει "
            f"με σύνδεσμο πληρωμής.",
        )
        if ready
        else ""
    )
    return _ans("receivables", " ".join(x for x in (lead, tail) if x), r)


async def _bills(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.bills_due(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    soon = d["due_soon"]
    if soon:
        first = soon[0]
        reply = t(
            f"{len(soon)} supplier bills, {e(d['due_soon_total_cents'])} in total, go out in the "
            f"next {d['days']} days. The first is {first['supplier']} ({e(first['amount_cents'])}) "
            f"on {ctx.day(first['pay_date'])}.",
            f"Τις επόμενες {d['days']} μέρες φεύγουν {len(soon)} λογαριασμοί προμηθευτών, "
            f"συνολικά {e(d['due_soon_total_cents'])}. Ο πρώτος είναι προς {first['supplier']} "
            f"({e(first['amount_cents'])}) στις {ctx.day(first['pay_date'])}.",
        )
    else:
        reply = t(
            f"No supplier bills are due in the next {d['days']} days.",
            f"Δεν λήγει κανένας λογαριασμός προμηθευτή τις επόμενες {d['days']} μέρες.",
        )
    big = d["biggest_later"]
    if big:
        reply += " " + t(
            f"The biggest one after that is {big['supplier']}, {e(big['amount_cents'])} on "
            f"{ctx.day(big['pay_date'])}.",
            f"Ο μεγαλύτερος μετά είναι προς {big['supplier']}, {e(big['amount_cents'])} στις "
            f"{ctx.day(big['pay_date'])}.",
        )
    return _ans("bills_due", reply, r)


async def _vat(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.vat(ctx)
    v, t, e = r.data["vat"], ctx.t, ctx.eur
    if not v:
        return _ans(
            "vat",
            t(
                "No VAT return falls in the next 90 days.",
                "Δεν πέφτει δήλωση ΦΠΑ τις επόμενες 90 μέρες.",
            ),
            r,
        )
    reply = t(
        f"Your {v['period']} VAT return is due on {ctx.day(v['due'])}: about "
        f"{e(v['amount_cents'])}, estimated from this quarter's sales.",
        f"Η δήλωση ΦΠΑ για το {v['period']} λήγει στις {ctx.day(v['due'])}: περίπου "
        f"{e(v['amount_cents'])}, με βάση τις πωλήσεις του τριμήνου.",
    )
    if r.data["reserve_proposal_ids"]:
        reply += " " + t(
            "Approve the reserve and Pyxis keeps that money aside so it isn't spent.",
            "Εγκρίνετε τη δέσμευση και η Pyxis κρατά τα χρήματα στην άκρη για να μην ξοδευτούν.",
        )
    return _ans("vat", reply, r)


async def _plan(ctx: Ctx, it: Intent, approve_all: bool = False) -> Answer:
    r = await tools.plan(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    props = d["proposals"]
    helpful = [p for p in props if p["impact_cents"] > 0 and p["agent"] != "financing"]
    name = "approve_all" if approve_all else "plan"
    if not d["gap_cents"]:
        if props:
            reply = t(
                f"There's no gap to close: your balance stays above zero. {len(props)} decisions "
                f"are still open if you want to tidy up.",
                f"Δεν υπάρχει κενό: το υπόλοιπο μένει πάνω από το μηδέν. Υπάρχουν ακόμα "
                f"{len(props)} ανοιχτές αποφάσεις αν θέλετε να τις τακτοποιήσετε.",
            )
        else:
            reply = t(
                "There's no gap to close: your balance stays above zero for the next 90 days.",
                "Δεν υπάρχει κενό: το υπόλοιπο μένει πάνω από το μηδέν τις επόμενες 90 μέρες.",
            )
        return _ans(name, reply, r)
    lead = t(
        f"You're {e(d['gap_cents'])} short on {ctx.day(d['lowest_date'])}.",
        f"Σας λείπουν {e(d['gap_cents'])} στις {ctx.day(d['lowest_date'])}.",
    )
    if not props:
        body = t(
            "No proposals are open yet: run the agents and they'll prepare a plan for you to approve.",
            "Δεν υπάρχουν ακόμα προτάσεις: τρέξτε τους πράκτορες και θα ετοιμάσουν πλάνο για έγκριση.",
        )
        return _ans(name, f"{lead} {body}", r)
    offer = d["financing_offer"]
    if helpful:
        after = d["gap_if_pending_approved_cents"]
        n = len(helpful)
        body = t(
            f"{n} {'actions' if n > 1 else 'action'} from the agents "
            f"{'raise' if n > 1 else 'raises'} your lowest point"
            + (f" and leave {e(after)} to cover" if after else " and close it completely")
            + ".",
            f"{n} {'ενέργειες' if n > 1 else 'ενέργεια'} των πρακτόρων "
            f"{'ανεβάζουν' if n > 1 else 'ανεβάζει'} το χαμηλότερο σημείο"
            + (f" και μένουν {e(after)} να καλυφθούν" if after else " και το κλείνουν εντελώς")
            + ".",
        )
        loan = d["loan_option"]
        if after and loan:
            body += " " + t(
                "Once you've approved them, the Financing agent offers a loan for the rest.",
                "Μόλις τις εγκρίνετε, ο πράκτορας χρηματοδότησης προτείνει δάνειο για τα υπόλοιπα.",
            )
    elif offer and offer["status"] == "proposed":
        body = t(
            f"What's left is covered by a {e(offer['amount_cents'])} loan at "
            f"{pct_text(round(offer['apr'] * 100, 1), 'en')}, {e(offer['monthly_cents'])} a month "
            f"for {offer['term_months']} months.",
            f"Το υπόλοιπο καλύπτεται με δάνειο {e(offer['amount_cents'])} με επιτόκιο "
            f"{pct_text(round(offer['apr'] * 100, 1), 'el')}, {e(offer['monthly_cents'])} τον μήνα "
            f"για {offer['term_months']} μήνες.",
        )
    else:
        body = t(
            f"{len(props)} decisions are open.",
            f"Υπάρχουν {len(props)} ανοιχτές αποφάσεις.",
        )
    tail = (
        t(
            "Tap each one below to approve it: nothing happens without you.",
            "Πατήστε καθεμία παρακάτω για να την εγκρίνετε: τίποτα δεν γίνεται χωρίς εσάς.",
        )
        if approve_all
        else t("Nothing happens until you approve.", "Τίποτα δεν γίνεται χωρίς την έγκρισή σας.")
    )
    return _ans(name, f"{lead} {body} {tail}", r)


async def _approve_all(ctx: Ctx, it: Intent) -> Answer:
    return await _plan(ctx, it, approve_all=True)


async def _run_agents(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.run_agents(ctx)
    n = r.data["open_proposals"]
    reply = ctx.t(
        f"{n} proposals are open right now. Tap below and the agents check your forecast again.",
        f"Αυτή τη στιγμή υπάρχουν {n} ανοιχτές προτάσεις. Πατήστε παρακάτω και οι πράκτορες "
        f"ελέγχουν ξανά την πρόβλεψη.",
    )
    return _ans("run_agents", reply, r)


def _purchase_label(ctx: Ctx, it: Intent) -> str:
    item = it.slots.get("item")
    if item:
        return item[1] if ctx.lang == "el" else item[0]
    return ctx.t("Purchase", "Αγορά")


async def _afford(ctx: Ctx, it: Intent) -> Answer:
    amount = it.slots.get("amount_cents")
    label = _purchase_label(ctx, it)
    if not amount:
        reply = ctx.t(
            "How much does it cost, and when would you pay? For example: "
            '"Can I afford a €3,000 oven in January?"',
            "Πόσο κοστίζει και πότε θα πληρώσετε; Για παράδειγμα: "
            "«Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον Ιανουάριο;»",
        )
        return _ans("afford", reply, None, ["oven", "lowest", "gap"], ctx.lang)
    when = it.slots.get("when")
    r = await tools.afford(
        ctx, label, amount, when.date if when else None, it.slots.get("instalments") or 1
    )
    d, t = r.data, ctx.t
    if d.get("error") == "beyond_horizon":
        reply = t(
            f"I can only check up to {ctx.day(d['horizon_end'])}, the 90 days the forecast covers. "
            f"Try a date before then.",
            f"Μπορώ να ελέγξω μόνο μέχρι τις {ctx.day(d['horizon_end'])}, τις 90 μέρες της "
            f"πρόβλεψης. Δοκιμάστε μια πιο κοντινή ημερομηνία.",
        )
        return _ans("afford", reply, r)
    parts = [d["headline"], d["detail"]]
    alts = [a for a in d["alternatives"] if a["kind"] != "financing" and a["verdict"] != "no"]
    fin = next((a for a in d["alternatives"] if a["kind"] == "financing"), None)
    if alts:
        a = alts[0]
        if a["kind"] == "split":
            parts.append(t(
                f"Split into {a['instalments']} monthly payments of {eur(a['instalment_cents'])} "
                f"from {_d(a['start_date'], 'en')}, it's a {'yes' if a['verdict'] == 'yes' else 'tight yes'}.",
                f"Σε {a['instalments']} μηνιαίες δόσεις των {eur(a['instalment_cents'], 'el')} από "
                f"τις {_d(a['start_date'], 'el')}, {'βγαίνει' if a['verdict'] == 'yes' else 'βγαίνει, αλλά σφιχτά'}.",
            ))  # fmt: skip
        elif a["kind"] == "later":
            parts.append(
                t(
                    f"Buying on {_d(a['start_date'], 'en')} instead works.",
                    f"Αν αγοράσετε στις {_d(a['start_date'], 'el')}, βγαίνει.",
                )
            )
        else:
            parts.append(
                t(
                    f"Up to {eur(a['amount_cents'])} on that date "
                    f"{'works' if a['verdict'] == 'yes' else 'keeps you above zero'}",
                    f"Αν ξοδέψετε έως {eur(a['amount_cents'], 'el')} εκείνη τη μέρα, "
                    f"{'βγαίνει' if a['verdict'] == 'yes' else 'μένετε πάνω από το μηδέν'}",
                )
                + (
                    t(
                        f", or about {eur(fin['amount_cents'])} of financing by {_d(fin['start_date'], 'en')} makes it comfortable.",
                        f", ή με χρηματοδότηση περίπου {eur(fin['amount_cents'], 'el')} έως τις {_d(fin['start_date'], 'el')} θα ήταν άνετο.",
                    )
                    if fin and not d["already_short"]
                    else "."
                )
            )
    elif d["already_short"]:
        feb = date.fromisoformat(d["current_lowest_date"]).month == 2
        gap_en, gap_el = (
            ("the February gap", "το κενό του Φεβρουαρίου") if feb else ("the gap", "το κενό")
        )
        if d.get("plan_open"):
            n = d["plan_open"]
            parts.append(t(
                f"Close {gap_en} first: the plan has {n} open action{'s' if n != 1 else ''} worth "
                f"{eur(d['plan_open_cents'])}. Approve {'them' if n != 1 else 'it'}, then ask me again.",
                f"Κλείστε πρώτα {gap_el}: το πλάνο έχει {n} "
                f"{'ανοιχτές ενέργειες' if n != 1 else 'ανοιχτή ενέργεια'} αξίας "
                f"{eur(d['plan_open_cents'], 'el')}. Εγκρίνετέ {'τες' if n != 1 else 'την'} και ρωτήστε με ξανά.",
            ))  # fmt: skip
        elif d.get("offer_open"):
            parts.append(t(
                f"The plan is already approved; the bank's financing offer closes {gap_en}. "
                "Accept it, then ask me again.",
                f"Το πλάνο έχει ήδη εγκριθεί· η πρόταση χρηματοδότησης της τράπεζας κλείνει {gap_el}. "
                "Αποδεχτείτε την και ρωτήστε με ξανά.",
            ))  # fmt: skip
        elif fin:
            parts.append(t(
                f"About {eur(fin['amount_cents'])} of financing by {_d(fin['start_date'], 'en')} would cover it.",
                f"Με χρηματοδότηση περίπου {eur(fin['amount_cents'], 'el')} έως τις {_d(fin['start_date'], 'el')} καλύπτεται.",
            ))  # fmt: skip
    elif fin:
        parts.append(t(
            f"About {eur(fin['amount_cents'])} of financing by {_d(fin['start_date'], 'en')} would make it comfortable.",
            f"Με χρηματοδότηση περίπου {eur(fin['amount_cents'], 'el')} έως τις {_d(fin['start_date'], 'el')} θα ήταν άνετο.",
        ))  # fmt: skip
    if d["already_short"]:
        chip_keys = ["gap", "financing", "lowest"]
    elif d["verdict"] == "no":
        chip_keys = ["financing", "lowest", "bills"]
    else:
        chip_keys = ["lowest", "owes", "bills"]
    # Offer "in 3 payments?" only when splitting it actually helps.
    if d["instalments"] == 1 and any(a["kind"] == "split" for a in alts):
        chip_keys = ["oven_split", *chip_keys[:2]]
    _add_cheaper_hint(ctx, it, amount, parts, r)
    await _add_growth_hint(ctx, it, d, parts, r)
    if amount >= 100_000:  # a big purchase: Pyxis's cash-or-loan comparison is one tap away
        from urllib.parse import urlencode

        r.actions.append(tools.nav(ctx.t("Cash or loan?", "Μετρητά ή δάνειο;"), "/funding?" + urlencode(
            {"purchase": "custom", "label": label, "amount": amount})))  # fmt: skip
    return _ans("afford", " ".join(parts), r, chip_keys, ctx.lang)


async def _add_growth_hint(ctx: Ctx, it: Intent, d: dict, parts: list[str], r: ToolResult) -> None:
    """An oven that's "not yet" once February is covered: the growth package funds one."""
    item = it.slots.get("item")
    if not item or item[0] != "Oven" or d["verdict"] != "no" or d["already_short"]:
        return
    g = await tools.growth(ctx)
    gd = g.data
    if not gd["bridge_applied"] or not gd["loan_amount_cents"]:
        return
    payback_en = (
        f"; it pays for itself in {gd['payback_months']} months" if gd["payback_months"] else ""
    )
    payback_el = f"· αποπληρώνεται σε {gd['payback_months']} μήνες" if gd["payback_months"] else ""
    parts.append(ctx.t(
        f"The growth package funds a {eur(gd['loan_amount_cents'])} oven over {gd['term_months']} "
        f"months at {eur(gd['monthly_cents'])} a month{payback_en}.",
        f"Το πακέτο ανάπτυξης χρηματοδοτεί φούρνο {eur(gd['loan_amount_cents'], 'el')} σε "
        f"{gd['term_months']} μήνες με {eur(gd['monthly_cents'], 'el')} τον μήνα{payback_el}.",
    ))  # fmt: skip
    r.actions.extend(g.actions)


async def _grow(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.growth(ctx)
    d, t = r.data, ctx.t
    if not d["loan_amount_cents"] or d["net_year_cents"] <= 0:
        reply = t(
            "With the numbers I have, the growth package doesn't pay for itself yet. "
            "Open the full plan to try other assumptions.",
            "Με τα στοιχεία που έχω, το πακέτο ανάπτυξης δεν αποπληρώνεται ακόμη. "
            "Ανοίξτε όλο το πλάνο για να δοκιμάσετε άλλες παραδοχές.",
        )
        return _ans("grow", reply, r)
    cover_en = f", so the repayments are covered {d['coverage']:g}×" if d["coverage"] else ""
    cover_el = (
        f", άρα οι δόσεις καλύπτονται {str(d['coverage']).removesuffix('.0').replace('.', ',')} φορές"
        if d["coverage"]
        else ""
    )
    payback_en = (
        f" The oven pays for itself in {d['payback_months']} months." if d["payback_months"] else ""
    )
    payback_el = (
        f" Ο φούρνος αποπληρώνει τον εαυτό του σε {d['payback_months']} μήνες."
        if d["payback_months"]
        else ""
    )
    reply = t(
        f"Yes: grow into your busiest days. Your Fridays, Saturdays and December are limited by "
        f"the oven. The Bank of Cyprus growth package is a {eur(d['loan_amount_cents'])} equipment "
        f"loan for a new oven ({d['term_months']} months, {eur(d['monthly_cents'])} a month), a "
        f"Jinius Marketplace shop and cheaper suppliers through Jinius Tenders. In year 1 that's "
        f"{eur(d['gain_year_cents'])} more cash against {eur(d['repayments_year_cents'])} of "
        f"repayments{cover_en}: {eur(d['net_year_cents'])} more for you.{payback_en}",
        f"Ναι: αναπτυχθείτε στις πιο γεμάτες σας μέρες. Τις Παρασκευές, τα Σάββατα και τον "
        f"Δεκέμβριο σάς περιορίζει ο φούρνος. Το πακέτο ανάπτυξης της Τράπεζας Κύπρου είναι δάνειο "
        f"εξοπλισμού {eur(d['loan_amount_cents'], 'el')} για νέο φούρνο ({d['term_months']} μήνες, "
        f"{eur(d['monthly_cents'], 'el')} τον μήνα), κατάστημα στο Jinius Marketplace και "
        f"φθηνότεροι προμηθευτές μέσω Jinius Tenders. Τον 1ο χρόνο φέρνει "
        f"{eur(d['gain_year_cents'], 'el')} επιπλέον μετρητά έναντι "
        f"{eur(d['repayments_year_cents'], 'el')} δόσεων{cover_el}: "
        f"{eur(d['net_year_cents'], 'el')} παραπάνω για εσάς.{payback_el}",
    )
    if d["application_ref"]:
        reply += " " + t(
            f"You've already applied (reference {d['application_ref']}).",
            f"Έχετε ήδη κάνει αίτηση (αριθμός αναφοράς {d['application_ref']}).",
        )
    return _ans("grow", reply, r)


def _add_cheaper_hint(ctx: Ctx, it: Intent, amount: int, parts: list[str], r: ToolResult) -> None:
    """One line with the cheapest comparable offer, when it costs less than what was asked."""
    item = it.slots.get("item")
    hint = tools.cheaper_hint(ctx, item[0] if item else None, amount)
    if hint:
        parts.append(hint[0])
        r.actions.append(hint[1])


async def _what_if(ctx: Ctx, it: Intent) -> Answer:
    amount = it.slots.get("amount_cents")
    if not amount:
        reply = ctx.t(
            'Tell me the amount and when, for example: "What if I lose a €2,000 order in December?"',
            "Πείτε μου το ποσό και πότε, για παράδειγμα: «Τι γίνεται αν χάσω παραγγελία 2.000 € "
            "τον Δεκέμβριο;»",
        )
        return _ans("what_if", reply, None, ["what_if", "lowest", "oven"], ctx.lang)
    sign = it.slots.get("sign", 1)
    when = it.slots.get("when")
    label = (
        ctx.t("Lost sale", "Χαμένη πώληση") if sign < 0 else ctx.t("Big order", "Μεγάλη παραγγελία")
    )
    r = await tools.what_if(ctx, label, sign * amount, when.date if when else None)
    d, t, e = r.data, ctx.t, ctx.eur
    if d.get("error"):
        reply = t(
            f"The forecast only reaches {ctx.day(d['horizon_end'])}; pick a date before then.",
            f"Η πρόβλεψη φτάνει μέχρι τις {ctx.day(d['horizon_end'])}· διαλέξτε πιο κοντινή ημερομηνία.",
        )
        return _ans("what_if", reply, r)
    what = t(
        f"{'Losing' if sign < 0 else 'Getting'} {e(amount)} on {ctx.day(d['on_date'])}",
        f"{'Αν χάσετε' if sign < 0 else 'Αν μπουν'} {e(amount)} στις {ctx.day(d['on_date'])}",
    )
    before, after = d["lowest_before_cents"], d["lowest_after_cents"]
    if after < 0:
        effect = t(
            f"moves your lowest point from {e(before)} to {e(after)} on {ctx.day(d['lowest_after_date'])}, "
            f"a gap of {e(-after)}.",
            f", το χαμηλότερο σημείο πάει από {e(before)} σε {e(after)} στις "
            f"{ctx.day(d['lowest_after_date'])}, δηλαδή κενό {e(-after)}.",
        )
    else:
        effect = t(
            f"moves your lowest point from {e(before)} to {e(after)} on {ctx.day(d['lowest_after_date'])}, "
            f"so you stay above zero.",
            f", το χαμηλότερο σημείο πάει από {e(before)} σε {e(after)} στις "
            f"{ctx.day(d['lowest_after_date'])}, άρα μένετε πάνω από το μηδέν.",
        )
    sep = "" if ctx.lang == "el" else " "
    reply = f"{what}{sep}{effect} " + t(
        "Nothing is saved unless you add it as a what-if.",
        "Δεν αποθηκεύεται τίποτα αν δεν το προσθέσετε ως σενάριο.",
    )
    return _ans("what_if", reply, r)


async def _financing(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.financing(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    o = d["offer"]
    if o and o["status"] in ("proposed", "approved", "executed"):
        state = {
            "proposed": t("is ready for your approval", "περιμένει την έγκρισή σας"),
            "approved": t("is approved", "έχει εγκριθεί"),
            "executed": t("is approved and paid out", "έχει εγκριθεί και εκταμιευτεί"),
        }[o["status"]]
        reply = t(
            f"A {e(o['amount_cents'])} working-capital loan {state}: "
            f"{pct_text(round(o['apr'] * 100, 1), 'en')} a year, {e(o['monthly_cents'])} a month "
            f"for {o['term_months']} months, {e(o['total_interest_cents'])} interest in total.",
            f"Ένα δάνειο κεφαλαίου κίνησης {e(o['amount_cents'])} {state}: επιτόκιο "
            f"{pct_text(round(o['apr'] * 100, 1), 'el')}, {e(o['monthly_cents'])} τον μήνα για "
            f"{o['term_months']} μήνες, {e(o['total_interest_cents'])} τόκοι συνολικά.",
        )
        if o["status"] == "proposed":
            reply += " " + t(
                f"With it your lowest point becomes {e(o['lowest_with_cents'])}.",
                f"Με αυτό το χαμηλότερο σημείο σας γίνεται {e(o['lowest_with_cents'])}.",
            )
        return _ans("financing", reply, r)
    if not d["gap_cents"]:
        reply = t(
            f"You don't need financing right now: there's no gap in the next 90 days. Your "
            f"indicative limit with the bank is about {e(d['indicative_limit_cents'])}.",
            f"Δεν χρειάζεστε χρηματοδότηση τώρα: δεν υπάρχει κενό τις επόμενες 90 μέρες. Το "
            f"ενδεικτικό σας όριο στην τράπεζα είναι περίπου {e(d['indicative_limit_cents'])}.",
        )
        return _ans("financing", reply, r)
    loan = next((o for o in d["options"] if o["id"] == "loan"), None)
    od = next((o for o in d["options"] if o["id"] == "overdraft"), None)
    reply = t(
        f"To cover the {e(d['gap_cents'])} gap",
        f"Για να καλυφθεί το κενό των {e(d['gap_cents'])}",
    )
    bits_en, bits_el = [], []
    if loan:
        bits_en.append(f"a {eur(loan['amount_cents'])} loan costs about {eur(loan['cost_cents'])}")
        bits_el.append(
            f"ένα δάνειο {eur(loan['amount_cents'], 'el')} κοστίζει περίπου {eur(loan['cost_cents'], 'el')}"
        )
    if od:
        bits_en.append(f"an overdraft about {eur(od['cost_cents'])}")
        bits_el.append(f"μια υπερανάληψη περίπου {eur(od['cost_cents'], 'el')}")
    reply += ", " + t(join(bits_en, "en"), join(bits_el, "el")) + "."
    if d["pending_actions"]:
        reply += " " + t(
            f"Approve the {d['pending_actions']} open actions first: they shrink the gap to "
            f"{e(d['gap_if_pending_approved_cents'])}, and then the Financing agent sizes the loan.",
            f"Εγκρίνετε πρώτα τις {d['pending_actions']} ανοιχτές ενέργειες: μικραίνουν το κενό "
            f"στα {e(d['gap_if_pending_approved_cents'])} και μετά ο πράκτορας χρηματοδότησης "
            f"προσαρμόζει το δάνειο.",
        )
    return _ans("financing", reply, r)


async def _brief(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.weekly_brief(ctx)
    d = r.data
    reply = f"{d['subject']}. {d['summary']}"
    return _ans("brief", reply, r)


# ---- Personal handlers -----------------------------------------------------------------------
async def _p_overview(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_overview(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    cur = next((a for a in d["accounts"] if a["kind"] == "current"), None)
    sav = next((a for a in d["accounts"] if a["kind"] == "savings"), None)
    m = d["month"]
    reply = t(
        f"Your net worth is {e(d['net_worth_cents'])}"
        + (f": {e(cur['balance_cents'])} in your current account" if cur else "")
        + (f" and {e(sav['balance_cents'])} in savings" if sav else "")
        + f". This month you've earned {e(m['income_cents'])} and spent {e(m['spent_cents'])}.",
        f"Η καθαρή σας θέση είναι {e(d['net_worth_cents'])}"
        + (f": {e(cur['balance_cents'])} στον τρεχούμενο" if cur else "")
        + (f" και {e(sav['balance_cents'])} στις αποταμιεύσεις" if sav else "")
        + f". Αυτόν τον μήνα μπήκαν {e(m['income_cents'])} και ξοδέψατε {e(m['spent_cents'])}.",
    )
    return _ans("p_overview", reply, r)


async def _p_spending(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_spending(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    top_en = [f"{c['label'].lower()} {eur(c['spent_cents'])}" for c in d["top"]]
    top_el = [f"{c['label'].lower()} {eur(c['spent_cents'], 'el')}" for c in d["top"]]
    reply = t(
        f"You've spent {e(d['spent_cents'])} this month out of {e(d['income_cents'])} coming in, "
        f"so you're saving {d['savings_rate_pct']}%. The biggest items: {join(top_en, 'en')}.",
        f"Αυτόν τον μήνα ξοδέψατε {e(d['spent_cents'])} από {e(d['income_cents'])} που μπήκαν, "
        f"άρα αποταμιεύετε το {d['savings_rate_pct']}%. Τα μεγαλύτερα: {join(top_el, 'el')}.",
    )
    return _ans("p_spending", reply, r)


async def _p_category(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_spending(ctx, it.slots["category"])
    d, t, e = r.data, ctx.t, ctx.eur
    spent, last = d["spent_cents"], d["last_month_cents"]
    label = d["label"]
    reply = t(
        f"You've spent {e(spent)} on {label.lower()} this month",
        f"Αυτόν τον μήνα ξοδέψατε {e(spent)} για {label.lower()}",
    )
    if d["count"]:
        reply += t(f" across {d['count']} payments", f" σε {d['count']} πληρωμές")
    if last:
        change = round((spent - last) / last * 100)
        if change > 5:
            reply += t(
                f", up {change}% on last month ({e(last)}).",
                f", {change}% πάνω από τον προηγούμενο μήνα ({e(last)}).",
            )
        elif change < -5:
            reply += t(
                f", down {-change}% on last month ({e(last)}).",
                f", {-change}% κάτω από τον προηγούμενο μήνα ({e(last)}).",
            )
        else:
            reply += t(
                f", about the same as last month ({e(last)}).",
                f", περίπου όσο και τον προηγούμενο μήνα ({e(last)}).",
            )
    else:
        reply += "."
    if d["budget_cents"]:
        left = d["budget_cents"] - spent
        reply += " " + (
            t(
                f"That leaves {e(left)} of your {e(d['budget_cents'])} budget.",
                f"Σας μένουν {e(left)} από τον προϋπολογισμό των {e(d['budget_cents'])}.",
            )
            if left >= 0
            else t(
                f"That's {e(-left)} over your {e(d['budget_cents'])} budget.",
                f"Είστε {e(-left)} πάνω από τον προϋπολογισμό των {e(d['budget_cents'])}.",
            )
        )
    if d["suggestion"]:
        reply += " " + t(
            f"Setting a budget could save you about {e(d['suggestion']['yearly_saving_cents'])} a year.",
            f"Με έναν προϋπολογισμό μπορείτε να γλιτώσετε περίπου "
            f"{e(d['suggestion']['yearly_saving_cents'])} τον χρόνο.",
        )
    return _ans("p_category", reply, r)


async def _p_subscriptions(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_subscriptions(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    n = len(d["subscriptions"])
    reply = t(
        f"You pay for {n} subscriptions, {e(d['monthly_total_cents'])} a month.",
        f"Πληρώνετε {n} συνδρομές, {e(d['monthly_total_cents'])} τον μήνα.",
    )
    if d["suggestions"]:
        saving = sum(s["yearly_saving_cents"] for s in d["suggestions"])
        k = len(d["suggestions"])
        reply += " " + t(
            f"{k} of them can be fixed (unused, paid twice or more expensive), saving {e(saving)} a year.",
            f"{'Μπορούν να διορθωθούν ' + str(k) if k > 1 else 'Μπορεί να διορθωθεί 1'} "
            f"(αχρησιμοποίητες, διπλές ή ακριβότερες) και γλιτώνετε {e(saving)} τον χρόνο.",
        )
    return _ans("p_subscriptions", reply, r)


async def _p_savings(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_savings(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    s = d["suggestions"]
    if not s:
        reply = t(
            "You've acted on every saving Pyxis found. I'll tell you when there's something new.",
            "Έχετε αξιοποιήσει όλες τις εξοικονομήσεις που βρήκε η Pyxis. Θα σας πω όταν "
            "βρεθεί κάτι νέο.",
        )
        return _ans("p_savings", reply, r)
    top = s[0]
    reply = t(
        f"Pyxis found {e(d['yearly_total_cents'])} a year in {len(s)} savings. The biggest: "
        f"{top['title'].rstrip('.')}, worth {e(top['yearly_saving_cents'])} a year. "
        f"Approve the ones you like below.",
        f"Η Pyxis βρήκε {e(d['yearly_total_cents'])} τον χρόνο σε {len(s)} εξοικονομήσεις. "
        f"Η μεγαλύτερη: {top['title'].rstrip('.')}, αξίας {e(top['yearly_saving_cents'])} τον "
        f"χρόνο. Εγκρίνετε όσες θέλετε παρακάτω.",
    )
    return _ans("p_savings", reply, r)


async def _p_safety_net(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_safety_net(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    months = d["months_covered"]
    months_el = f"{months:g}".replace(".", ",")
    reply = t(
        f"Your safety net is {e(d['current_cents'])}, enough for {months:g} months of essential "
        f"costs. The target is {d['target_months']} months ({e(d['target_cents'])}), so "
        f"{e(d['missing_cents'])} to go.",
        f"Το αποθεματικό σας είναι {e(d['current_cents'])}, αρκετό για {months_el} μήνες βασικών "
        f"εξόδων. Ο στόχος είναι {d['target_months']} μήνες ({e(d['target_cents'])}), άρα λείπουν "
        f"{e(d['missing_cents'])}.",
    )
    if d["move_idle_cash"]:
        reply += " " + t(
            f"{d['move_idle_cash']['title']}: moving it would help.",
            f"{d['move_idle_cash']['title']}: αν τα μεταφέρετε, βοηθάει.",
        )
    return _ans("p_safety_net", reply, r)


async def _p_goals(ctx: Ctx, it: Intent) -> Answer:
    r = tools.personal_goals(ctx)
    goals, t, e = r.data["goals"], ctx.t, ctx.eur
    if not goals:
        reply = t(
            'You don\'t have any goals yet. Try: "Save €2,000 for a car by June".',
            "Δεν έχετε ακόμα στόχους. Δοκιμάστε: «Θέλω να μαζέψω 2.000 ευρώ για αυτοκίνητο "
            "μέχρι τον Ιούνιο».",
        )
        return _ans("p_goals", reply, r, ["p_goal", "p_save", "p_safety"], ctx.lang)
    parts = []
    for g in goals[:2]:
        due = date.fromisoformat(g["target_date"])
        track_en = "on track" if g["on_track"] else "behind"
        track_el = "είστε εντός στόχου" if g["on_track"] else "υστερείτε"
        parts.append(t(
            f"{g['name']}: {e(g['saved_cents'])} of {e(g['target_cents'])} saved; "
            f"{e(g['monthly_needed_cents'])} a month until {month_name(due, 'en')} {due.year} ({track_en}).",
            f"{g['name']}: έχετε μαζέψει {e(g['saved_cents'])} από {e(g['target_cents'])}· "
            f"χρειάζονται {e(g['monthly_needed_cents'])} τον μήνα μέχρι τον "
            f"{month_name(due, 'el', 'acc')} {due.year} ({track_el}).",
        ))  # fmt: skip
    return _ans("p_goals", " ".join(parts), r)


async def _p_invest(ctx: Ctx, it: Intent) -> Answer:
    amount = it.slots.get("amount_cents")
    r = tools.personal_invest(ctx, amount)
    d, t, e = r.data, ctx.t, ctx.eur
    risk = d["profile"]["risk"]
    risk_el = {"cautious": "συντηρητικό", "balanced": "ισορροπημένο", "growth": "αναπτυξιακό"}[risk]
    mix_en = ", ".join(f"{a['pct']}% {a['label'].lower()}" for a in d["allocation"])
    mix_el = ", ".join(f"{a['pct']}% {a['label'].lower()}" for a in d["allocation"])
    names = [p["name"] for p in d["fitting_products"][:2]]
    if amount:
        lead = t(
            f"For {e(amount)} with your {risk} profile, a mix of {mix_en} fits, expected around "
            f"{pct_text(d['expected_return_pct'], 'en')} a year (about "
            f"{e(d['in_10_years_cents'])} in 10 years).",
            f"Για {e(amount)} με το {risk_el} προφίλ σας ταιριάζει κατανομή {mix_el}, με "
            f"αναμενόμενη απόδοση γύρω στο {pct_text(d['expected_return_pct'], 'el')} τον χρόνο "
            f"(περίπου {e(d['in_10_years_cents'])} σε 10 χρόνια).",
        )
        if amount > d["investable_cents"]:
            safe = t(
                f"Careful: only {e(d['investable_cents'])} is safe to invest after your bills and "
                f"safety net.",
                f"Προσοχή: μόνο {e(d['investable_cents'])} μπορείτε να επενδύσετε με ασφάλεια, "
                f"αφού καλύψετε λογαριασμούς και αποθεματικό.",
            )
        else:
            safe = t(
                f"You can afford it: {e(d['investable_cents'])} is free to invest after bills and "
                f"your safety net.",
                f"Το αντέχετε: μένουν {e(d['investable_cents'])} ελεύθερα για επένδυση μετά τους "
                f"λογαριασμούς και το αποθεματικό.",
            )
    else:
        lead = t(
            f"Your profile is {risk}: {mix_en}, expected around "
            f"{pct_text(d['expected_return_pct'], 'en')} a year.",
            f"Το προφίλ σας είναι {risk_el}: {mix_el}, με αναμενόμενη απόδοση γύρω στο "
            f"{pct_text(d['expected_return_pct'], 'el')} τον χρόνο.",
        )
        safe = t(
            f"{e(d['investable_cents'])} is free to invest after bills and your safety net.",
            f"Μπορείτε να επενδύσετε {e(d['investable_cents'])} μετά τους λογαριασμούς και το "
            f"αποθεματικό.",
        )
    fits = (
        t(f"Good fits: {join(names, 'en')}.", f"Ταιριάζουν: {join(names, 'el')}.") if names else ""
    )
    note = t(
        "This is guidance, not investment advice.", "Είναι καθοδήγηση, όχι επενδυτική συμβουλή."
    )
    return _ans("p_invest", " ".join(x for x in (lead, safe, fits, note) if x), r)


async def _p_goal_create(ctx: Ctx, it: Intent) -> Answer:
    amount = it.slots.get("amount_cents")
    when = it.slots.get("when")
    name = it.slots.get("name") or ctx.t("Savings goal", "Στόχος αποταμίευσης")
    if not amount or not when:
        reply = ctx.t(
            'Tell me how much and by when, for example: "Save €2,000 for a car by June".',
            "Πείτε μου πόσα και μέχρι πότε, για παράδειγμα: «Θέλω να μαζέψω 2.000 ευρώ για "
            "αυτοκίνητο μέχρι τον Ιούνιο».",
        )
        return _ans("p_goal_create", reply, None, ["p_goal", "p_goals", "p_save"], ctx.lang)
    target = when.date
    if target <= ctx.today:  # "by November" in November means next year
        target = date(target.year + 1, target.month, 1)
    r = tools.prepare_goal(ctx, name, amount, target)
    d, t, e = r.data, ctx.t, ctx.eur
    reply = t(
        f"To save {e(amount)} towards your {name.lower()} goal by {month_name(target, 'en')} "
        f"{target.year}, put aside {e(d['monthly_cents'])} a month "
        f"for {d['months']} months.",
        f"Για να μαζέψετε {e(amount)} για «{name}» μέχρι τον {month_name(target, 'el', 'acc')} "
        f"{target.year}, χρειάζεται να βάζετε στην άκρη {e(d['monthly_cents'])} τον μήνα για "
        f"{d['months']} μήνες.",
    )
    reply += " " + (
        t(
            f"That fits: you save about {e(d['spare_monthly_cents'])} a month beyond your other goals.",
            f"Βγαίνει: αποταμιεύετε περίπου {e(d['spare_monthly_cents'])} τον μήνα πέρα από τους "
            f"άλλους στόχους σας.",
        )
        if d["fits"]
        else t(
            f"That's more than the {e(d['spare_monthly_cents'])} a month you usually have spare, so "
            f"a later date may be easier.",
            f"Είναι περισσότερα από τα {e(d['spare_monthly_cents'])} που συνήθως σας περισσεύουν "
            f"τον μήνα, οπότε μια πιο μακρινή ημερομηνία ίσως είναι πιο εύκολη.",
        )
    )
    reply += " " + t(
        "Tap below to create the goal.", "Πατήστε παρακάτω για να δημιουργηθεί ο στόχος."
    )
    return _ans("p_goal_create", reply, r)


async def _p_afford(ctx: Ctx, it: Intent) -> Answer:
    amount = it.slots.get("amount_cents")
    label = _purchase_label(ctx, it)
    if not amount:
        reply = ctx.t(
            'How much does it cost? For example: "Can I afford an €800 laptop?"',
            "Πόσο κοστίζει; Για παράδειγμα: «Μπορώ να αγοράσω υπολογιστή 800 ευρώ;»",
        )
        return _ans("p_afford", reply, None, ["p_spent", "p_safety", "p_save"], ctx.lang)
    r = tools.personal_afford(ctx, label, amount)
    d, t, e = r.data, ctx.t, ctx.eur
    base = t(
        f"After the next 30 days of bills and spending you have about {e(d['spare_cents'])} spare "
        f"in your current account.",
        f"Μετά τους λογαριασμούς και τα έξοδα των επόμενων 30 ημερών σας περισσεύουν περίπου "
        f"{e(d['spare_cents'])} στον τρεχούμενο.",
    )
    verdict = {
        "yes": t(f"Yes, {e(amount)} fits comfortably.", f"Ναι, τα {e(amount)} χωράνε άνετα."),
        "tight": t(
            f"Yes, but it's tight: {e(amount)} would eat into the money your safety net still needs.",
            f"Ναι, αλλά σφιχτά: τα {e(amount)} θα έτρωγαν από τα χρήματα που χρειάζεται ακόμα το "
            f"αποθεματικό σας.",
        ),
        "no": t(
            f"Not yet: {e(amount)} would leave you {e(-d['left_after_cents'])} short.",
            f"Όχι ακόμα: με {e(amount)} θα σας έλειπαν {e(-d['left_after_cents'])}.",
        ),
    }[d["verdict"]]
    parts = [verdict, base]
    _add_cheaper_hint(ctx, it, amount, parts, r)
    return _ans("p_afford", " ".join(parts), r)


# ---- Offers handlers (both sides) ------------------------------------------------------------
async def _offers_savings(ctx: Ctx, it: Intent) -> Answer:
    category = it.slots.get("offers_category")
    r = tools.cost_savings(ctx, category)
    d, t, e = r.data, ctx.t, ctx.eur
    open_ = [i for i in d["items"] if i["status"] == "open"]
    if category and not d["items"]:
        what = offers_engine.category_label(category, ctx.lang)
        reply = t(
            f"You already pay a good price for {what}: no offer of the same quality is at least "
            f"3% cheaper in the catalogue.",
            f"Πληρώνετε ήδη καλή τιμή για {what}: δεν υπάρχει προσφορά ίδιας ποιότητας τουλάχιστον "
            f"3% φθηνότερη στον κατάλογο.",
        )
        return _ans("offers_savings", reply, r)
    if not open_:
        reply = t(
            "You've already acted on every cheaper supplier Pyxis found. I'll tell you when a new "
            "offer shows up.",
            "Έχετε ήδη αξιοποιήσει όλους τους φθηνότερους προμηθευτές που βρήκε η Pyxis. Θα σας πω "
            "όταν εμφανιστεί νέα προσφορά.",
        )
        return _ans("offers_savings", reply, r)
    top = open_[0]
    if category:
        reply = t(
            f"{top['candidate_supplier']} sells the same quality {top['label']} for "
            f"{e(top['candidate_unit_price_cents'])}/{top['unit']} instead of "
            f"{e(top['current_unit_price_cents'])} from {top['current_supplier']}: about "
            f"{e(top['saving_year_cents'])} a year less ({pct_text(top['saving_pct'], 'en')}).",
            f"Η {top['candidate_supplier']} πουλά {top['label']} ίδιας ποιότητας στα "
            f"{e(top['candidate_unit_price_cents'])}/{top['unit']} αντί για "
            f"{e(top['current_unit_price_cents'])} από την {top['current_supplier']}: περίπου "
            f"{e(top['saving_year_cents'])} λιγότερα τον χρόνο ({pct_text(top['saving_pct'], 'el')}).",
        )
    else:
        n = len(open_)
        total = d["open_year_cents"]
        reply = t(
            f"Pyxis found {n} cheaper supplier{'s' if n != 1 else ''} of the same quality, worth "
            f"{e(total)} a year. The biggest: {top['label']} from {top['candidate_supplier']}, "
            f"{e(top['saving_year_cents'])} a year.",
            f"Η Pyxis βρήκε {n} {'φθηνότερους προμηθευτές' if n != 1 else 'φθηνότερο προμηθευτή'} "
            f"ίδιας ποιότητας, αξίας {e(total)} τον χρόνο. Η μεγαλύτερη εξοικονόμηση: "
            f"{top['label']} από την {top['candidate_supplier']}, {e(top['saving_year_cents'])} "
            f"τον χρόνο.",
        )
    reply += " " + t(
        "Tap to request a quote via Jinius: nothing is ordered or paid.",
        "Πατήστε για αίτημα προσφοράς μέσω Jinius: δεν γίνεται καμία παραγγελία ή πληρωμή.",
    )
    return _ans("offers_savings", reply, r)


async def _offers_search(ctx: Ctx, it: Intent) -> Answer:
    category = it.slots.get("offers_category")
    r = tools.offers_search(ctx, offers_engine.category_label(category, "en"), category)
    d, t, e = r.data, ctx.t, ctx.eur
    what = offers_engine.category_label(d["category"] or category, ctx.lang, "acc")
    if not d["results"]:
        reply = t(
            f"I couldn't find offers for {what or 'that'} in the catalogue.",
            f"Δεν βρήκα προσφορές για {what or 'αυτό'} στον κατάλογο.",
        )
        return _ans("offers_search", reply, r)
    best = next((o for o in d["results"] if o["best"]), d["results"][0])
    cheapest = d["results"][0]
    rating_el = f"{best['rating']:.1f}".replace(".", ",")
    reply = t(
        f"I found {d['count']} offers for {what}. Best value: {best['supplier']} "
        f"({best['product']}) for {e(best['unit_price_cents'])}, rated {best['rating']:.1f}.",
        f"Βρήκα {d['count']} προσφορές για {what}. Καλύτερη επιλογή: {best['supplier']} "
        f"({best['product']}) στα {e(best['unit_price_cents'])}, με βαθμολογία {rating_el}.",
    )
    if cheapest["id"] != best["id"]:
        reply += " " + t(
            f"The cheapest, {cheapest['supplier']} at {e(cheapest['unit_price_cents'])}, is rated "
            f"lower.",
            f"Η φθηνότερη προσφορά, της {cheapest['supplier']} στα "
            f"{e(cheapest['unit_price_cents'])}, έχει χαμηλότερη βαθμολογία.",
        )
    reply += " " + t(
        "Prices are from the demo catalogue.", "Οι τιμές είναι από τον κατάλογο επίδειξης."
    )
    return _ans("offers_search", reply, r)


# ---- City (both sides) -----------------------------------------------------------------------
async def _city_fees(ctx: Ctx, it: Intent) -> Answer:
    r = tools.city_fees(ctx)
    d, t, e = r.data, ctx.t, ctx.eur
    household = d["payer"] == "household"
    open_items = [i for i in d["items"] if i["status"] != "scheduled"]
    if not d["items"]:
        reply = t(
            "You don't owe Nicosia Municipality anything right now.",
            "Δεν οφείλετε τίποτα στον Δήμο Λευκωσίας αυτή τη στιγμή.",
        )
    elif not open_items:
        reply = t(
            "Everything you owe Nicosia Municipality is already scheduled through Bank of Cyprus.",
            "Ό,τι οφείλετε στον Δήμο Λευκωσίας είναι ήδη προγραμματισμένο μέσω Τράπεζας Κύπρου.",
        )
    else:
        names = join([i["name"] for i in open_items], ctx.lang)
        due = f"{ctx.day(d['next_due'])} {d['next_due'][:4]}"
        reply = t(
            f"{'At home you' if household else 'You'} owe Nicosia Municipality about "
            f"{e(d['total_cents'])}: {names}, due by {due} (estimates until the bill arrives).",
            f"{'Για το σπίτι οφείλετε' if household else 'Οφείλετε'} στον Δήμο Λευκωσίας περίπου "
            f"{e(d['total_cents'])}: {names}, ως τις {due} (εκτιμήσεις μέχρι να έρθει ο "
            f"λογαριασμός).",
        )
        if d["next_due"] > horizon_end(ctx.today).isoformat():
            reply += " " + t(
                "Nothing is due in the next 90 days, so it isn't in your forecast.",
                "Τίποτα δεν λήγει τις επόμενες 90 μέρες, γι' αυτό δεν είναι στην πρόβλεψη.",
            )
        reply += " " + t(
            "Tap below to schedule it through Bank of Cyprus for the due date.",
            "Πατήστε πιο κάτω για να το προγραμματίσετε μέσω Τράπεζας Κύπρου για την ημερομηνία λήξης.",
        )
    if d["not_owed"]:
        reply += " " + t(
            "No property tax for you: you rent, so the owner pays it.",
            "Φόρο ακίνητης ιδιοκτησίας δεν πληρώνετε: νοικιάζετε, οπότε τον πληρώνει ο ιδιοκτήτης.",
        )
    return _ans("city_fees", reply, r)


async def _city_weather(ctx: Ctx, it: Intent) -> Answer:
    r = await tools.city_weather(ctx)
    return _ans("city_weather", r.data["summary"], r)


# ---- General handlers -----------------------------------------------------------------------
async def _greeting(ctx: Ctx, it: Intent) -> Answer:
    reply = ctx.t(
        "Hello! Ask me about your cash, invoices, spending or savings, in English or Greek.",
        "Γεια σας! Ρωτήστε με για τα μετρητά, τα τιμολόγια, τα έξοδα ή τις αποταμιεύσεις σας, "
        "στα ελληνικά ή στα αγγλικά.",
    )
    return _ans("greeting", reply)


async def _thanks(ctx: Ctx, it: Intent) -> Answer:
    return _ans("thanks", ctx.t("You're welcome!", "Παρακαλώ!"))


async def _help(ctx: Ctx, it: Intent) -> Answer:
    if ctx.workspace == "personal":
        reply = ctx.t(
            "I read your accounts and answer with real numbers: spending by category, "
            "subscriptions, savings ideas, your safety net, goals and investing. I can prepare "
            "actions, like creating a goal, but you always tap to approve.",
            "Διαβάζω τους λογαριασμούς σας και απαντώ με πραγματικά νούμερα: έξοδα ανά "
            "κατηγορία, συνδρομές, ιδέες εξοικονόμησης, αποθεματικό, στόχους και επενδύσεις. "
            "Ετοιμάζω ενέργειες, όπως έναν νέο στόχο, αλλά εσείς πάντα πατάτε για έγκριση.",
        )
    else:
        reply = ctx.t(
            "I read your live forecast, invoices and bills: your lowest point, who owes you, "
            "what's due, VAT, financing and whether you can afford a purchase. I prepare actions "
            "from the agents, but nothing happens until you tap to approve. Like a compass, I "
            "show the way; you decide.",
            "Διαβάζω τη ζωντανή πρόβλεψη, τα τιμολόγια και τους λογαριασμούς σας: το χαμηλότερο "
            "σημείο, ποιος σας χρωστά, τι λήγει, ΦΠΑ, χρηματοδότηση και αν αντέχετε μια αγορά. "
            "Ετοιμάζω ενέργειες από τους πράκτορες, αλλά τίποτα δεν γίνεται χωρίς την έγκρισή σας. "
            "Όπως μια πυξίδα, δείχνω τον δρόμο· εσείς αποφασίζετε.",
        )
    return _ans("help", reply, None, DEFAULT_CHIPS[ctx.workspace][:3], ctx.lang)


async def _switch(ctx: Ctx, it: Intent) -> Answer:
    target = it.slots.get("target", "personal")
    if target == "personal":
        reply = ctx.t("Here's your personal side.", "Πάμε στα προσωπικά σας οικονομικά.")
        action = tools.nav(ctx.t("Open personal", "Άνοιγμα προσωπικών"), "/personal")
        keys = DEFAULT_CHIPS["personal"][:3]
    else:
        reply = ctx.t("Back to the business.", "Πίσω στην επιχείρηση.")
        action = tools.nav(ctx.t("Open business", "Άνοιγμα επιχείρησης"), "/")
        keys = DEFAULT_CHIPS["business"][:3]
    return Answer("switch_workspace", reply, [], [action], chips(keys, ctx.lang))


async def _next_actions(ctx: Ctx, it: Intent) -> Answer:
    """The top three next best actions (app/actions), each one tap away."""
    r = await tools.next_actions(ctx)
    keys = (
        ["overview", "gap", "grow"]
        if ctx.workspace == "business"
        else ["p_save", "p_goals", "p_invest"]
    )
    acts = r.data["actions"]
    if not acts:
        reply = ctx.t(
            "Nothing needs you right now: your plan is in place. I'll tell you when something does.",
            "Τίποτα δεν χρειάζεται την προσοχή σας τώρα: το πλάνο σας ισχύει. Θα σας πω όταν "
            "χρειαστεί κάτι.",
        )
        return _ans("next_actions", reply, None, keys, ctx.lang)
    lines = [
        f"{n}. {a['title']}" + (f" ({a['benefit']})" if a["benefit"] else "")
        for n, a in enumerate(acts, start=1)
    ]
    head = ctx.t("Your next best moves:", "Οι επόμενες καλύτερες κινήσεις σας:")
    return _ans("next_actions", "\n".join([head, *lines]), r, keys, ctx.lang)


async def _unknown(ctx: Ctx, it: Intent) -> Answer:
    reply = ctx.t(
        "I can't do that yet. Here are some things I can answer:",
        "Αυτό δεν μπορώ να το κάνω ακόμα. Να μερικά πράγματα που μπορώ να απαντήσω:",
    )
    return _ans("unknown", reply, None, DEFAULT_CHIPS[ctx.workspace][:3], ctx.lang)


HANDLERS: dict[str, Any] = {
    "overview": _overview,
    "lowest_point": _lowest,
    "cash_today": _cash,
    "receivables": _receivables,
    "payment_status": jcc_tool.handle,
    "bills_due": _bills,
    "vat": _vat,
    "plan": _plan,
    "approve_all": _approve_all,
    "run_agents": _run_agents,
    "afford": _afford,
    "what_if": _what_if,
    "financing": _financing,
    "grow": _grow,
    "brief": _brief,
    "p_overview": _p_overview,
    "p_spending": _p_spending,
    "p_category": _p_category,
    "p_subscriptions": _p_subscriptions,
    "p_savings": _p_savings,
    "p_safety_net": _p_safety_net,
    "p_goals": _p_goals,
    "p_invest": _p_invest,
    "p_goal_create": _p_goal_create,
    "p_afford": _p_afford,
    "offers_savings": _offers_savings,
    "offers_search": _offers_search,
    "city_fees": _city_fees,
    "city_weather": _city_weather,
    **jinius_answers.HANDLERS,
    **opportunity_answers.HANDLERS,
    **loan_answers.HANDLERS,
    "greeting": _greeting,
    "thanks": _thanks,
    "help": _help,
    "switch_workspace": _switch,
    "next_actions": _next_actions,
    "unknown": _unknown,
}


# ---- Starter prompts --------------------------------------------------------------------------
async def starters(ctx: Ctx) -> list[str]:
    """Four starter prompts based on the current state (shown in the empty chat)."""
    lang = ctx.lang
    if ctx.workspace == "personal":
        sc, state = ctx.personal()
        ov = personal.overview(sc, state)
        out = []
        rising = [
            c
            for c in ov["categories"]
            if c["last_month_cents"] and c["spent_cents"] > c["last_month_cents"] * 1.2
        ]
        if rising:
            label = tools._cat_label(ctx, rising[0]["key"]).lower()
            out.append(ctx.t(f"How much did I spend on {label}?", f"Πόσα ξόδεψα για {label};"))
        else:
            out.append(CHIPS["p_spent"][1 if lang == "el" else 0])
        out.append(CHIPS["p_save"][1 if lang == "el" else 0])
        out.append(CHIPS["p_invest"][1 if lang == "el" else 0])
        out.append(CHIPS["p_goal"][1 if lang == "el" else 0])
        return out
    f = await ctx.forecast()
    out = []
    if f.gap_cents:
        m = f.lowest_date
        out.append(ctx.t(
            f"How do I close the {month_name(m, 'en')} gap?",
            f"Πώς κλείνω το κενό του {month_name(m, 'el')};",
        ))  # fmt: skip
    else:
        out.append(CHIPS["lowest"][1 if lang == "el" else 0])
    inputs = await ctx.inputs()
    late = (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE)
    if any(i.status in late and i.due_date < ctx.today for i in inputs.invoices):
        out.append(CHIPS["owes"][1 if lang == "el" else 0])
    else:
        out.append(CHIPS["bills"][1 if lang == "el" else 0])
    # A purchase a month or so out, inside the 90-day horizon.
    target = ctx.today.replace(day=1)
    target = date(target.year + (target.month + 1) // 12, (target.month + 1) % 12 + 1, 1)
    if target > horizon_end(ctx.today):
        target = ctx.today
    out.append(ctx.t(
        f"Can I afford a €3,000 oven in {month_name(target, 'en')}?",
        f"Μπορώ να αγοράσω φούρνο 3.000 ευρώ τον {month_name(target, 'el', 'acc')};",
    ))  # fmt: skip
    out.append(CHIPS["lowest" if f.gap_cents else "overview"][1 if lang == "el" else 0])
    return out


# docs/ideas.md B1, B2, B4, J1: extra answers and two extra lines (app/assistant/banking_answers.py)
from app.assistant import banking_answers  # noqa: E402

banking_answers.install(HANDLERS)
opportunity_answers.install(HANDLERS)

# Equipment and stock (app/inventory): servicing, reorders, replacements
from app.assistant import inventory_answers  # noqa: E402

HANDLERS.update(inventory_answers.HANDLERS)

# Funding advisor (app/funding) and guided plans (app/plans_guided)
from app.assistant import funding_answers  # noqa: E402

HANDLERS.update(funding_answers.HANDLERS)

# Personal side (B2C): staff get Pyxis free, checkout instalments, home and car goals
from app.assistant import b2c_answers  # noqa: E402

HANDLERS.update(b2c_answers.HANDLERS)
