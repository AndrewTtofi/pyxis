# ruff: noqa: E501  (bilingual replies)
"""Assistant answers about equipment and stock (app/inventory): "what needs servicing?", "do I need
to reorder flour?", "should I replace the oven?" (and in Greek). Read only: the replies quote
GET /inventory/needs and offer the need's one main action as a call the owner taps (warranty
claim, a Jinius quote, a payment the buffer can take, a Jinius order request). Paths are in the
panel's allow-list (assistant-panel.tsx). A loan needs the consent screen, so it links to the page.
"""

from __future__ import annotations

from typing import Any

from app.assistant.intents import Intent
from app.assistant.tools import Ctx, ToolResult, call, item, list_card, nav
from app.integrations.factory import get_offers_provider
from app.inventory import state as inv_state


async def _data(ctx: Ctx) -> tuple[dict[str, Any], list[dict], list[dict]]:
    from app.routers.inventory import _build_needs, _oven_payback, _rows  # noqa: PLC0415

    inputs = await ctx.inputs()
    st = inv_state.read(ctx.db, inputs.today)
    needs = _build_needs(ctx.db, inputs, get_offers_provider(), st, await _oven_payback())
    assets, stock = _rows(st, inputs)
    return needs, assets, stock


def _action(ctx: Ctx, n: dict) -> dict | None:
    """The need's one main action, as an assistant call (or a link for the loan)."""
    opt = next((o for o in n["options"] if o["kind"] == n.get("primary")), None)
    if n.get("primary") == "fix_gap":
        return nav(ctx.t("Close the gap first", "Πρώτα το κενό"), "/")
    if not opt or not opt.get("enabled"):
        return None
    if opt["kind"] == "free_fix":
        return call(ctx.t("Claim under warranty", "Επισκευή με την εγγύηση"), opt["path"],
                    ctx.t("Warranty claim logged", "Το αίτημα εγγύησης καταγράφηκε"))  # fmt: skip
    if opt["kind"] == "jinius_tender" and opt.get("path"):
        return call(ctx.t("Request quotes via Jinius Tenders", "Προσφορές μέσω Jinius Tenders"), opt["path"],
                    ctx.t("Quotes requested", "Ζητήθηκαν προσφορές"))  # fmt: skip
    if opt["kind"] == "cash":
        return call(ctx.t(f"Pay {ctx.eur(n['cost_cents'])} from cash", f"Πληρωμή {ctx.eur(n['cost_cents'])} με μετρητά"),
                    opt["path"], ctx.t("In your plan", "Στο πλάνο σας"),
                    body={**(opt.get("body") or {}), "amount_cents": n["cost_cents"]})  # fmt: skip
    if opt["kind"] == "loan":
        return nav(
            ctx.t("Get pre-approved with BoC", "Προέγκριση από την Τράπεζα Κύπρου"), "/inventory"
        )
    return None


def _card(ctx: Ctx, title: str, needs: list[dict]) -> dict:
    words = {"now": ("Now", "Τώρα"), "soon": ("Soon", "Σύντομα"), "ok": ("OK", "Εντάξει")}
    return list_card(title, [
        item(ctx.t(n["title"], n["title_el"]), f"{ctx.t(*words[n['level']])}, {ctx.day(n['date'])}", n["cost_cents"] or None)
        for n in needs
    ])  # fmt: skip


async def inventory_tool(ctx: Ctx, topic: str = "overview", asset: str | None = None,
                         stock: str | None = None) -> ToolResult:  # fmt: skip
    """The data the Claude engine gets; the rules engine words it below."""
    needs, assets, rows = await _data(ctx)
    live = [n for n in needs["needs"] if n["status"] == "open"]
    if topic == "service":
        live = [n for n in live if n["kind"] in ("service", "warranty")]
    elif topic == "replace":
        live = [n for n in live if n["kind"] == "replace" and (not asset or any(
            a["id"] == n["item_id"] and a["kind"] == asset for a in assets))]  # fmt: skip
    elif topic == "reorder":
        live = [n for n in live if n["kind"] == "reorder" and (not stock or any(
            s["id"] == n["item_id"] and s["category"] == stock for s in rows))]  # fmt: skip
    actions = [a for a in (_action(ctx, n) for n in live[:1]) if a]
    actions.append(nav(ctx.t("Open Inventory", "Άνοιγμα αποθέματος"), "/inventory"))
    cards = (
        [_card(ctx, ctx.t("Equipment and stock", "Εξοπλισμός και απόθεμα"), live[:4])]
        if live
        else []
    )
    data = {
        "topic": topic,
        "needs": [
            {
                k: n[k]
                for k in (
                    "id",
                    "title",
                    "plain",
                    "plain_el",
                    "date",
                    "cost_cents",
                    "level",
                    "recommendation",
                    "primary",
                )
            }
            for n in live
        ],  # fmt: skip
        "stock": [
            {
                k: s[k]
                for k in ("category", "name", "level", "days_cover", "next_delivery", "status")
            }
            for s in rows
        ],
        "assets": [
            {
                k: a[k]
                for k in ("kind", "name", "age_years", "years_left", "condition", "next_service")
            }
            for a in assets
        ],
    }
    return ToolResult(data, cards, actions)


async def inventory(ctx: Ctx, it: Intent):
    from app.assistant.rules_engine import Answer  # noqa: PLC0415  (rules_engine imports this module)

    topic = it.slots.get("inv_topic") or "overview"
    asset, stock = it.slots.get("inv_asset"), it.slots.get("inv_stock")
    r = await inventory_tool(ctx, topic, asset, stock)
    found = r.data["needs"]
    lang_plain = "plain_el" if ctx.lang == "el" else "plain"
    sentences = [n[lang_plain] for n in found[:3]]

    if topic == "reorder" and not found:
        rows = [s for s in r.data["stock"] if not stock or s["category"] == stock]
        parts = []
        for s in rows[:3]:
            name = s["name"].split(",")[0]
            days = round(s["days_cover"] or 0)
            nxt = s["next_delivery"]
            parts.append(ctx.t(
                f"{name}: enough for about {days} days" + (f", and the next delivery is on {ctx.day(nxt)}." if nxt else "."),
                f"{name}: φτάνει για περίπου {days} ημέρες" + (f" και η επόμενη παράδοση είναι στις {ctx.day(nxt)}." if nxt else "."),
            ))  # fmt: skip
        el_names = {s["category"]: s for s in r.data["stock"]}
        if stock and stock in el_names:
            reply = ctx.t("No, not yet. ", "Όχι ακόμα. ") + " ".join(parts)
        else:
            reply = ctx.t(
                "Nothing needs reordering right now. ", "Δεν χρειάζεται νέα παραγγελία τώρα. "
            ) + " ".join(parts)
    elif topic == "replace" and not found:
        rows = [a for a in r.data["assets"] if not asset or a["kind"] == asset]
        a = rows[0] if rows else None
        reply = (
            ctx.t(f"Not yet. Your {a['name'].split(',')[0].lower()} is {int(a['age_years'])} years old with about {a['years_left']:g} years of life left.",
                  f"Όχι ακόμα. {a['name'].split(',')[0]}: {int(a['age_years'])} ετών, με περίπου {str(a['years_left']).replace('.', ',')} χρόνια ζωής ακόμα.")
            if a else ctx.t("Nothing needs replacing right now.", "Τίποτα δεν χρειάζεται αντικατάσταση τώρα.")
        )  # fmt: skip
    elif not found:
        reply = ctx.t("Nothing needs servicing or money in the next 90 days.",
                      "Τίποτα δεν χρειάζεται συντήρηση ή χρήματα τις επόμενες 90 ημέρες.")  # fmt: skip
    else:
        lead = {
            "service": ctx.t(f"{len(found)} item{'s' if len(found) != 1 else ''} need{'' if len(found) != 1 else 's'} servicing or a repair soon.",
                             f"{len(found)} {'στοιχεία χρειάζονται' if len(found) != 1 else 'στοιχείο χρειάζεται'} συντήρηση ή επισκευή σύντομα."),
            "reorder": ctx.t("Yes.", "Ναι."),
            "replace": ctx.t("It's time to plan it.", "Ήρθε η ώρα να το σχεδιάσετε."),
            "overview": ctx.t(f"{len(found)} thing{'s' if len(found) != 1 else ''} coming up for your equipment and stock.",
                              f"{len(found)} {'θέματα' if len(found) != 1 else 'θέμα'} για τον εξοπλισμό και το απόθεμα."),
        }[topic]  # fmt: skip
        reply = " ".join([lead, *sentences])
        if topic == "replace" and found[0]["recommendation"] == "loan":
            reply += " " + ctx.t(
                "Paying it from cash would break your safety buffer, so Pyxis suggests the Bank of Cyprus equipment loan, or buying it through the Jinius Marketplace.",
                "Με μετρητά θα χαλούσε το αποθεματικό ασφαλείας, γι' αυτό η Pyxis προτείνει το δάνειο εξοπλισμού της Τράπεζας Κύπρου ή αγορά μέσω Jinius Marketplace.",
            )  # fmt: skip
    return Answer("inventory", reply, r.cards, r.actions, [])


HANDLERS = {"inventory": inventory}
