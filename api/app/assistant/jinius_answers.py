"""Assistant answers for the Jinius network features (J2-J4), rules engine.

Read only, like every tool: the replies quote the Jinius state and offer call actions the owner
must tap (send an invitation, award a tender, create the shop draft). Those endpoints audit.
"""

from __future__ import annotations

from typing import Any

from app.assistant.intents import Intent
from app.assistant.tools import Ctx, call, item, list_card, nav
from app.integrations.jinius.base import JiniusUnavailable
from app.jinius_hub import invites, shop, tenders

MAX_ACTIONS = 3
CHIPS = {
    "jinius_invite": (
        "Invite my suppliers to Jinius",
        "Προσκάλεσε τους προμηθευτές μου στο Jinius",
    ),
    "jinius_tenders": ("How are my tenders going?", "Πώς πάνε οι διαγωνισμοί μου;"),
    "jinius_shop": ("Create my Jinius shop", "Φτιάξε το κατάστημά μου στο Jinius"),
}
MOCK = (
    "(Jinius is a mock until its API is shared.)",
    "(Το Jinius είναι προσομοίωση μέχρι να διατεθεί το API του.)",
)


def _answer(ctx: Ctx, intent: str, reply: str, cards=None, actions=None):
    from app.assistant.rules_engine import Answer  # lazy: rules_engine imports this module

    others = [k for k in CHIPS if k != intent]
    chips = [CHIPS[k][1 if ctx.lang == "el" else 0] for k in others]
    return Answer(intent, f"{reply} {ctx.t(*MOCK)}", cards or [], actions or [], chips)


def _unavailable(ctx: Ctx, intent: str):
    return _answer(
        ctx,
        intent,
        ctx.t(
            "Jinius isn't connected here, so I can't reach its network yet.",
            "Το Jinius δεν είναι συνδεδεμένο εδώ, οπότε δεν μπορώ να φτάσω στο δίκτυό του ακόμα.",
        ),
    )


async def jinius_invite(ctx: Ctx, it: Intent):
    try:
        d = await invites.suppliers(ctx.db, ctx.jinius)
    except JiniusUnavailable:
        return _unavailable(ctx, "jinius_invite")
    todo = [i for i in d["items"] if i["status"] == "proposed"]
    invited = [i for i in d["items"] if i["status"] == "invited"]
    if not todo:
        reply = ctx.t(
            "Every supplier you pay is already on Jinius or invited.",
            "Όλοι οι προμηθευτές που πληρώνετε είναι ήδη στο Jinius ή έχουν προσκληθεί.",
        )
        if invited:
            names = ", ".join(i["name"] for i in invited)
            reply += " " + ctx.t(f"Waiting to join: {names}.", f"Αναμένεται να εγγραφούν: {names}.")
    else:
        names = ", ".join(i["name"] for i in todo)
        n = len(todo)
        reply = ctx.t(
            f"{n} supplier{'s' if n != 1 else ''} you pay {'are' if n != 1 else 'is'} not on Jinius "
            f"yet: {names}. The Procurement agent has an invitation ready for each; tap to send it.",
            f"{n} {'προμηθευτές' if n != 1 else 'προμηθευτής'} που πληρώνετε δεν "
            f"είναι ακόμα στο Jinius: {names}. Ο βοηθός προμηθειών έχει "
            f"έτοιμη πρόσκληση για τον καθένα· πατήστε για αποστολή.",
        )
    cards = []
    if d["items"]:
        status_word = {
            "on_jinius": ctx.t("on Jinius", "στο Jinius"),
            "proposed": ctx.t("not on Jinius", "εκτός Jinius"),
            "invited": ctx.t("invited", "προσκλήθηκε"),
            "dismissed": ctx.t("not on Jinius", "εκτός Jinius"),
        }
        cards.append(
            list_card(
                ctx.t("Your suppliers on Jinius", "Οι προμηθευτές σας στο Jinius"),
                [item(i["name"], status_word[i["status"]], i["open_cents"]) for i in d["items"]],
            )
        )
    actions: list[dict[str, Any]] = [
        call(
            ctx.t(f"Invite {i['name']} to Jinius", f"Πρόσκληση της {i['name']} στο Jinius"),
            f"/jinius/suppliers/{i['supplier_id']}/invite",
            ctx.t("Invitation sent", "Η πρόσκληση στάλθηκε"),
        )
        for i in todo[:MAX_ACTIONS]
    ]
    actions.append(
        nav(ctx.t("See your suppliers", "Δείτε τους προμηθευτές"), "/offers#jinius-suppliers")
    )
    return _answer(ctx, "jinius_invite", reply, cards, actions)


async def jinius_tenders(ctx: Ctx, it: Intent):
    try:
        d = await tenders.list_out(ctx.db, ctx.jinius)
    except JiniusUnavailable:
        return _unavailable(ctx, "jinius_tenders")
    items = d["items"]
    actions: list[dict[str, Any]] = []
    if not items:
        reply = ctx.t(
            "You have no Jinius tenders yet. Request a quote on a cheaper supplier and Pyxis opens "
            "a tender with three suppliers.",
            "Δεν έχετε ακόμα διαγωνισμούς στο Jinius. Ζητήστε προσφορά από φθηνότερο προμηθευτή και "
            "η Pyxis ανοίγει διαγωνισμό με τρεις προμηθευτές.",
        )
        actions.append(nav(ctx.t("Open suppliers & offers", "Άνοιγμα προμηθευτών"), "/offers"))
        return _answer(ctx, "jinius_tenders", reply, [], actions)
    parts = []
    for t in items[:MAX_ACTIONS]:
        label = ctx.t(t["label"], t["label_el"])
        cmp = t["comparison"]
        winner = next((r for r in cmp["replies"] if r["reply_id"] == cmp["winner_reply_id"]), None)
        if t["status"] == "open":
            parts.append(
                ctx.t(
                    f"{label}: sent to {len(t['invitees'])} suppliers, waiting for replies.",
                    f"{label}: στάλθηκε σε {len(t['invitees'])} προμηθευτές, αναμονή απαντήσεων.",
                )
            )
        elif t["status"] == "replies_in":
            parts.append(
                ctx.t(
                    f"{label}: {len(cmp['replies'])} replies in.",
                    f"{label}: ήρθαν {len(cmp['replies'])} απαντήσεις.",
                )
                + " "
                + (ctx.t(cmp["recommendation"], cmp["recommendation_el"]) or "")
            )
            if winner:
                actions.append(
                    call(
                        ctx.t(f"Award {winner['supplier']}", f"Ανάθεση στην {winner['supplier']}"),
                        f"/jinius/tenders/{t['tender_id']}/award",
                        ctx.t("Awarded", "Ανατέθηκε"),
                        body={"reply_id": winner["reply_id"]},
                    )
                )
        else:
            awarded = next(
                (r for r in cmp["replies"] if r["reply_id"] == t["awarded_reply_id"]), None
            )
            who = awarded["supplier"] if awarded else "?"
            parts.append(ctx.t(f"{label}: awarded to {who}.", f"{label}: ανατέθηκε στην {who}."))
    reply = " ".join(parts)
    cards = [
        list_card(
            ctx.t("Your Jinius tenders", "Οι διαγωνισμοί σας στο Jinius"),
            [
                item(
                    ctx.t(t["label"], t["label_el"]),
                    {
                        "open": ctx.t("waiting for replies", "αναμονή απαντήσεων"),
                        "replies_in": ctx.t("replies in", "ήρθαν απαντήσεις"),
                        "awarded": ctx.t("awarded", "ανατέθηκε"),
                    }[t["status"]],
                    t["comparison"]["saving_year_cents"] or None,
                )
                for t in items[:6]
            ],
        )
    ]
    actions.append(nav(ctx.t("See the tenders", "Δείτε τους διαγωνισμούς"), "/offers"))
    return _answer(ctx, "jinius_tenders", reply, cards, actions)


async def jinius_shop(ctx: Ctx, it: Intent):
    try:
        d = await shop.get(ctx.db, ctx.jinius)
    except JiniusUnavailable:
        return _unavailable(ctx, "jinius_shop")
    products = d["draft"]["products"]
    names = ", ".join(ctx.t(p["name"], p["name_el"]) for p in products[:4])
    if d["shop"]:
        reply = ctx.t(
            f"Your Jinius Marketplace shop draft is ready with {len(d['shop']['products'])} "
            f"products. Jinius reviews it before it goes live.",
            f"Το προσχέδιο του καταστήματός σας στο Jinius Marketplace είναι έτοιμο με "
            f"{len(d['shop']['products'])} προϊόντα. Το Jinius το ελέγχει πριν δημοσιευτεί.",
        )
        actions = [nav(ctx.t("See the shop preview", "Δείτε την προεπισκόπηση"), "/jinius#shop")]
    else:
        reply = ctx.t(
            f"I can create a Jinius Marketplace shop draft with your products: {names} and more. "
            f"Nothing goes live until Jinius reviews it.",
            f"Μπορώ να φτιάξω προσχέδιο καταστήματος στο Jinius Marketplace με τα προϊόντα σας: "
            f"{names} και άλλα. Τίποτα δεν δημοσιεύεται πριν το ελέγξει το Jinius.",
        )
        actions = [
            call(
                ctx.t("Create my shop draft", "Δημιουργία προσχεδίου καταστήματος"),
                "/jinius/shop",
                ctx.t("Shop draft created", "Το προσχέδιο δημιουργήθηκε"),
            ),
            nav(ctx.t("See the growth plan", "Δείτε το πλάνο ανάπτυξης"), "/financing#grow"),
        ]
    cards = [
        list_card(
            ctx.t("Products in the shop", "Προϊόντα στο κατάστημα"),
            [item(ctx.t(p["name"], p["name_el"]), None, p["price_cents"]) for p in products],
        )
    ]
    return _answer(ctx, "jinius_shop", reply, cards, actions)


HANDLERS = {
    "jinius_invite": jinius_invite,
    "jinius_tenders": jinius_tenders,
    "jinius_shop": jinius_shop,
}
