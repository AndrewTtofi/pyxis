"""Assistant answers for Jinius sales opportunities (business) and Jinius Marketplace purchases
(personal), rules engine. Read only: the replies quote the opportunity feed and the listings and
offer call actions the owner must tap (send to Jinius with consent, take an approved order, buy in
cash). Those endpoints audit. Paths are in the panel's allow-list (assistant-panel.tsx).
"""

from __future__ import annotations

from app.assistant.intents import Intent
from app.assistant.tools import Ctx, call, item, list_card, nav
from app.opportunities import marketplace
from app.opportunities import service as opps

MAX_LISTINGS = 3
MAX_BUY = 2
STATUS = {
    "open": ("new", "νέα"),
    "submitted": ("with Jinius", "στο Jinius"),
    "in_review": ("with Jinius", "στο Jinius"),
    "approved": ("approved by Jinius", "εγκρίθηκε από το Jinius"),
    "needs_info": ("Jinius needs information", "το Jinius ζητά στοιχεία"),
    "declined": ("declined", "απορρίφθηκε"),
    "won": ("taken", "αποδεκτή"),
    "dismissed": ("not now", "όχι τώρα"),
    "expired": ("expired", "έληξε"),
}


def _answer(intent: str, reply: str, cards=None, actions=None, chips=None):
    from app.assistant.rules_engine import Answer  # lazy: rules_engine imports this module

    return Answer(intent, reply, cards or [], actions or [], chips or [])


async def opportunities(ctx: Ctx, it: Intent):
    d = await opps.list_out(ctx.db, ctx.bank, ctx.jinius)
    live = [x for x in d["items"] if x["status"] not in ("dismissed", "expired", "won")]
    new = [x for x in live if x["status"] == "open"]
    approved = [x for x in live if x["status"] == "approved"]
    parts: list[str] = []
    if new:
        first = new[0]
        parts.append(ctx.t(
            f"{len(new)} new order request{'s' if len(new) != 1 else ''} on Jinius. "
            f"The first: {first['title']} for {ctx.eur(first['value_cents'])}, margin "
            f"{ctx.eur(first['margin_cents'])}; ingredients cost {ctx.eur(first['cash']['up_front_cents'])} "
            f"up front and the buyer pays on {ctx.day(first['cash']['first_payment_date'])}.",
            f"{len(new)} {'νέα αιτήματα παραγγελίας' if len(new) != 1 else 'νέο αίτημα παραγγελίας'} "
            f"στο Jinius. Το πρώτο: {first['title_el']} για {ctx.eur(first['value_cents'])}, περιθώριο "
            f"{ctx.eur(first['margin_cents'])}· οι πρώτες ύλες κοστίζουν "
            f"{ctx.eur(first['cash']['up_front_cents'])} προκαταβολικά και ο αγοραστής πληρώνει στις "
            f"{ctx.day(first['cash']['first_payment_date'])}.",
        ))  # fmt: skip
        if first["financing"]["needed"]:
            parts.append(ctx.t(
                f"It needs about {ctx.eur(first['financing']['amount_cents'])} of financing.",
                f"Χρειάζεται χρηματοδότηση περίπου {ctx.eur(first['financing']['amount_cents'])}.",
            ))  # fmt: skip
        parts.append(ctx.t(
            "Nothing goes to Jinius until you consent; your forecast changes only if you take an "
            "approved order.",
            "Τίποτα δεν πάει στο Jinius χωρίς τη συγκατάθεσή σας· η πρόβλεψη αλλάζει μόνο αν "
            "αποδεχτείτε μια εγκεκριμένη παραγγελία.",
        ))  # fmt: skip
    elif approved:
        parts.append(ctx.t(
            f"Jinius approved {approved[0]['title']}. Take it to add its cash flows to your forecast.",
            f"Το Jinius ενέκρινε: {approved[0]['title_el']}. Αποδεχτείτε τη για να μπουν οι ροές της "
            f"στην πρόβλεψη.",
        ))  # fmt: skip
    else:
        parts.append(ctx.t("No new order requests on Jinius right now.",
                           "Δεν υπάρχουν νέα αιτήματα παραγγελίας στο Jinius αυτή τη στιγμή."))  # fmt: skip
    cards = []
    if live:
        cards.append(list_card(
            ctx.t("Opportunities on Jinius", "Ευκαιρίες στο Jinius"),
            [item(ctx.t(x["title"], x["title_el"]),
                  ctx.t(f"{STATUS[x['status']][0]} · margin {x['margin_pct']:g}% · risk {x['risk']['grade']}",
                        f"{STATUS[x['status']][1]} · περιθώριο {str(x['margin_pct']).replace('.', ',')}% · "
                        f"κίνδυνος {x['risk']['grade']}"),
                  x["value_cents"]) for x in live],
        ))  # fmt: skip
    actions = []
    for x in approved[:1]:
        actions.append(call(
            ctx.t(f"Take the order ({ctx.eur(x['value_cents'])})", f"Αποδοχή παραγγελίας ({ctx.eur(x['value_cents'])})"),
            f"/opportunities/{x['id']}/confirm",
            ctx.t("Order taken; it's in your forecast", "Η παραγγελία μπήκε στην πρόβλεψη"),
        ))  # fmt: skip
    for x in new[:1]:
        actions.append(call(
            ctx.t("Send to Jinius with my data summary", "Αποστολή στο Jinius με σύνοψη των στοιχείων μου"),
            f"/opportunities/{x['id']}/accept",
            ctx.t("Sent to Jinius", "Στάλθηκε στο Jinius"),
            body={"consent": True},
        ))  # fmt: skip
    actions.append(
        nav(ctx.t("See all opportunities", "Όλες οι ευκαιρίες"), "/jinius#opportunities")
    )
    return _answer("opportunities", " ".join(parts) + " " + ctx.t(*_MOCK), cards, actions,
                   [ctx.t("What's my lowest point?", "Ποιο είναι το χαμηλότερο σημείο μου;")])  # fmt: skip


_MOCK = ("(Jinius is a mock until its API is shared.)",
         "(Το Jinius είναι προσομοίωση μέχρι να διατεθεί το API του.)")  # fmt: skip


async def marketplace_offers(ctx: Ctx, it: Intent):
    q = it.slots.get("query") or ""
    d = marketplace.search(q)
    balance = marketplace.personal_balance(ctx.db)
    found = d["items"][:MAX_LISTINGS]
    what = d["category_label_el"] if ctx.lang == "el" else d["category_label"]
    if not found:
        reply = ctx.t(f"I found no {what} on the Jinius Marketplace.",
                      f"Δεν βρήκα {what} στο Jinius Marketplace.")  # fmt: skip
        return _answer("marketplace", reply)
    first = found[0]
    reply = ctx.t(
        f"On the Jinius Marketplace first: {first['title']} for {ctx.eur(first['total_cents'])}, "
        f"delivered in {first['delivery_days']} days. {first['label']}.",
        f"Πρώτα από το Jinius Marketplace: {first['title_el']} για {ctx.eur(first['total_cents'])}, "
        f"παράδοση σε {first['delivery_days']} ημέρες. {first['label_el']}.",
    )
    if balance is not None:
        if first["total_cents"] <= balance:
            reply += " " + ctx.t(
                f"Your current account covers it in cash ({ctx.eur(balance - first['total_cents'])} left).",
                f"Ο τρεχούμενος λογαριασμός σας την καλύπτει με μετρητά (μένουν "
                f"{ctx.eur(balance - first['total_cents'])}).",
            )  # fmt: skip
        else:
            reply += " " + ctx.t(
                "Your current account doesn't cover it in cash; a Bank of Cyprus smart loan can spread it.",
                "Ο τρεχούμενος λογαριασμός σας δεν την καλύπτει με μετρητά· ένα έξυπνο δάνειο της "
                "Τράπεζας Κύπρου μπορεί να την κατανείμει.",
            )  # fmt: skip
    cards = [list_card(
        ctx.t("Jinius Marketplace offers (mock)", "Προσφορές Jinius Marketplace (προσομοίωση)"),
        [item(ctx.t(x["title"], x["title_el"]),
              ctx.t(f"{x['merchant']} · {x['delivery_days']} days · ★ {x['rating']:g}",
                    f"{x['merchant']} · {x['delivery_days']} ημέρες · ★ {str(x['rating']).replace('.', ',')}"),
              x["total_cents"]) for x in found],
    )]  # fmt: skip
    actions = []
    for x in [x for x in found if balance is None or x["total_cents"] <= balance][:MAX_BUY]:
        actions.append(call(
            ctx.t(f"Buy from {x['merchant']} in cash ({ctx.eur(x['total_cents'])})",
                  f"Αγορά από {x['merchant']} με μετρητά ({ctx.eur(x['total_cents'])})"),
            "/marketplace/orders",
            ctx.t("Ordered on Jinius", "Η παραγγελία στάλθηκε μέσω Jinius"),
            body={"listing_id": x["id"], "pay_with": "cash", "amount_cents": x["total_cents"]},
        ))  # fmt: skip
    cat = d["category"] or q
    actions.append(nav(ctx.t("Compare prices", "Σύγκριση τιμών"), f"/personal/offers?q={cat}"))
    return _answer("marketplace", reply + " " + ctx.t(*_MOCK), cards, actions)


HANDLERS = {"opportunities": opportunities, "marketplace": marketplace_offers}


def install(handlers: dict) -> None:
    """Personal "Can I afford it?" also shows matching Jinius Marketplace offers first."""
    p_afford = handlers["p_afford"]

    async def p_afford_plus(ctx: Ctx, it: Intent):
        a = await p_afford(ctx, it)
        item_names = it.slots.get("item") or ()
        category = next((c for c in map(marketplace.detect_category, item_names) if c), None)
        if not category or not it.slots.get("amount_cents"):
            return a
        found = marketplace.search(category)["items"][:MAX_LISTINGS]
        if not found:
            return a
        first = found[0]
        a.reply += " " + ctx.t(
            f"On the Jinius Marketplace: {first['title']} for {ctx.eur(first['total_cents'])} "
            f"({first['label']}).",
            f"Στο Jinius Marketplace: {first['title_el']} για {ctx.eur(first['total_cents'])} "
            f"({first['label_el']}).",
        )
        a.cards = [
            list_card(
                ctx.t(
                    "Jinius Marketplace offers (mock)", "Προσφορές Jinius Marketplace (προσομοίωση)"
                ),
                [
                    item(ctx.t(x["title"], x["title_el"]), x["merchant"], x["total_cents"])
                    for x in found
                ],
            ),
            *a.cards,
        ]
        a.actions = [
            *a.actions,
            nav(ctx.t("See the offers", "Δείτε τις προσφορές"), f"/personal/offers?q={category}"),
        ]
        return a

    handlers["p_afford"] = p_afford_plus
