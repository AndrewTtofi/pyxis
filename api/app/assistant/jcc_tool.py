"""Assistant: "did the hotel pay?" / "πλήρωσε το ξενοδοχείο;", answered from JCC order status.

The tool (shared by both engines) finds the customer named in the question, reads that
customer's invoices and JCC pay links, and re-reads open links from the gateway
(getOrderStatusExtended.do), so the answer is the gateway's, not a cached guess.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.assistant.intents import Intent, normalise
from app.assistant.tools import Ctx, ToolResult, approve_proposal, item, list_card, nav
from app.config import get_settings
from app.integrations.jcc import service as jcc
from app.integrations.jcc.base import JccError, OrderStatus
from app.integrations.jinius.base import InvoiceStatus
from app.models import JccOrder

if TYPE_CHECKING:
    from app.assistant.rules_engine import Answer

# Greek (normalised) words for the kinds of customer in a name -> the English word in the name
GREEK_WORDS = {
    "ξενοδοχ": "hotel",
    "καφε": "cafe",
    "καφετερ": "cafe",
    "σχολ": "canteen",
    "κυλικει": "canteen",
    "καντιν": "canteen",
    "γραφει": "business",
    "επιχειρηματικ": "business",
}
STOP = {"the", "did", "has", "have", "paid", "pay", "yet", "invoice", "their", "they", "from"}


def find_customer(question: str, names: list[str]) -> str | None:
    """The customer a question names: a word of their name, or its Greek equivalent."""
    text = normalise(question)
    words = set(re.findall(r"\w+", text))
    for stem, en in GREEK_WORDS.items():
        if any(w.startswith(stem) for w in words):
            words.add(en)
    best, score = None, 0
    for name in names:
        tokens = {t for t in re.findall(r"\w+", normalise(name)) if len(t) >= 4 and t not in STOP}
        hit = len(tokens & words)
        if hit > score:
            best, score = name, hit
    return best


def _method(ctx: Ctx, m: str | None) -> str:
    en, el = jcc.METHOD_LABELS.get(m or "card", jcc.METHOD_LABELS["card"])
    return ctx.t(en, el)


async def payment_status(ctx: Ctx, question: str = "", customer: str | None = None) -> ToolResult:
    inputs = await ctx.inputs()
    names = sorted({i.customer_name for i in inputs.invoices})
    who = (
        customer
        if customer in names
        else find_customer(customer or question, names)
        if (customer or question)
        else None
    )
    orders = list(ctx.db.scalars(select(JccOrder).order_by(JccOrder.id.desc())))
    gw = jcc.build_gateway(get_settings(), ctx.db)

    # Re-read open pay links from the gateway (the customer may have just paid)
    live: dict[str, int | None] = {}
    for o in orders:
        if o.status == "registered" and (who is None or o.customer == who):
            try:
                live[o.order_id] = (await gw.status(o.order_id)).orderStatus
            except JccError:
                live[o.order_id] = None

    def order_data(o: JccOrder) -> dict:
        code = live.get(o.order_id)
        return {
            "order_id": o.order_id,
            "order_number": o.order_number,
            "invoice_number": o.invoice_number,
            "customer": o.customer,
            "amount_cents": o.amount_cents,
            "status": o.status,
            "gateway_order_status": code
            if code is not None
            else {"paid": 2, "refunded": 4, "declined": 6, "reversed": 3}.get(o.status, 0),
            "method": o.method,
            "paid_on": o.paid_on.isoformat() if o.paid_on else None,
        }

    mine = [o for o in orders if who is None or o.customer == who]
    open_invoices = sorted(
        (
            i
            for i in inputs.invoices
            if i.status in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE)
            and (who is None or i.customer_name == who)
        ),
        key=lambda i: i.due_date,
    )
    pending = {
        (p.payload or {}).get("invoice_id"): p
        for p in ctx.open_proposals()
        if p.kind == "collections.reminder"
    }
    data = {
        "customer": who,
        "gateway": gw.mode,
        "orders": [order_data(o) for o in mine[:10]],
        "open_invoices": [
            {
                "invoice_id": i.invoice_id,
                "number": i.number,
                "customer": i.customer_name,
                "amount_cents": i.amount_cents,
                "due_date": i.due_date.isoformat(),
                "days_overdue": max(0, (ctx.today - i.due_date).days),
                "reminder_proposal_id": pending[i.invoice_id].id
                if i.invoice_id in pending
                else None,
            }
            for i in open_invoices
        ],
        "status_codes": "0 registered (not paid), 1 pre-authorised, 2 paid, 3 reversed, "
        "4 refunded, 6 declined",
    }
    cards = []
    paid = [o for o in mine if o.status == "paid"]
    if paid:
        cards.append(
            list_card(
                ctx.t("Card payments (JCC)", "Πληρωμές με κάρτα (JCC)"),
                [
                    item(
                        o.customer or ctx.t("At the counter", "Στο ταμείο"),
                        f"{o.invoice_number or o.order_number} · {_method(ctx, o.method)}"
                        + (f" · {ctx.day(o.paid_on)}" if o.paid_on else ""),
                        o.amount_cents,
                    )
                    for o in paid[:6]
                ],
            )
        )
    actions = [
        approve_proposal(ctx, pending[i.invoice_id])
        for i in open_invoices
        if i.invoice_id in pending
    ][:2]
    actions.append(nav(ctx.t("See invoices", "Δείτε τα τιμολόγια"), "/invoices"))
    return ToolResult(data, cards, actions)


async def handle(ctx: Ctx, it: Intent) -> Answer:
    from app.assistant.rules_engine import Answer

    users = it.slots.get("question") or ""
    r = await payment_status(ctx, users)
    d, t, e = r.data, ctx.t, ctx.eur
    who = d["customer"]
    paid = [o for o in d["orders"] if o["status"] == "paid"]
    if who and paid:
        o = paid[0]
        reply = t(
            f"Yes. {who} paid invoice {o['invoice_number']} ({e(o['amount_cents'])}) by "
            f"{_method(ctx, o['method'])} on {ctx.day(o['paid_on'])}, through the JCC pay link. "
            "The money is already in your forecast.",
            f"Ναι. Ο πελάτης {who} εξόφλησε το τιμολόγιο {o['invoice_number']} "
            f"({e(o['amount_cents'])}) με {_method(ctx, o['method'])} στις {ctx.day(o['paid_on'])}, "
            "μέσω του συνδέσμου πληρωμής JCC. Τα χρήματα είναι ήδη στην πρόβλεψή σας.",
        )
    elif who and d["open_invoices"]:
        inv = max(d["open_invoices"], key=lambda i: i["days_overdue"])
        link = next(
            (
                o
                for o in d["orders"]
                if o["invoice_number"] == inv["number"] and o["status"] == "registered"
            ),
            None,
        )
        late = (
            t(f", {inv['days_overdue']} days late", f", με {inv['days_overdue']} μέρες καθυστέρηση")
            if inv["days_overdue"]
            else ""
        )
        lead = t(
            f"Not yet. {who} hasn't paid invoice {inv['number']} ({e(inv['amount_cents'])}){late}.",
            f"Όχι ακόμα. Ο πελάτης {who} δεν έχει εξοφλήσει το τιμολόγιο {inv['number']} "
            f"({e(inv['amount_cents'])}){late}.",
        )
        if link and link["gateway_order_status"] == OrderStatus.DECLINED:
            tail = t(
                "Their last card payment was declined.",
                "Η τελευταία πληρωμή με κάρτα απορρίφθηκε.",
            )
        elif link:
            tail = t(
                "JCC shows the pay link as registered, not paid yet.",
                "Η JCC δείχνει τον σύνδεσμο πληρωμής ως καταχωρημένο, όχι ακόμα πληρωμένο.",
            )
        else:
            tail = t("No pay link has gone out yet.", "Δεν έχει σταλεί ακόμα σύνδεσμος πληρωμής.")
        if inv["reminder_proposal_id"]:
            tail += t(
                " A reminder with the pay link is ready for your approval.",
                " Μια υπενθύμιση με τον σύνδεσμο πληρωμής περιμένει την έγκρισή σας.",
            )
        reply = f"{lead} {tail}"
    elif who:
        reply = t(
            f"{who} has nothing open with you right now.",
            f"Ο πελάτης {who} δεν έχει ανοιχτά τιμολόγια αυτή τη στιγμή.",
        )
    elif paid:
        total = sum(o["amount_cents"] for o in paid)
        reply = t(
            f"{len(paid)} card payment{'s' if len(paid) > 1 else ''} came in through JCC, "
            f"{e(total)} in all. The latest: {paid[0]['customer'] or 'the counter QR'}, "
            f"{e(paid[0]['amount_cents'])}.",
            f"Ήρθαν {len(paid)} πληρωμές με κάρτα μέσω JCC, συνολικά {e(total)}. Η πιο πρόσφατη: "
            f"{paid[0]['customer'] or 'το QR του ταμείου'}, {e(paid[0]['amount_cents'])}.",
        )
    else:
        n = len([o for o in d["orders"] if o["status"] == "registered"])
        reply = t(
            f"No card payments through JCC yet. {n} pay link{'s are' if n != 1 else ' is'} open.",
            f"Δεν έχουν έρθει ακόμα πληρωμές με κάρτα μέσω JCC. Ανοιχτοί σύνδεσμοι πληρωμής: {n}.",
        )
    return Answer("payment_status", reply, r.cards, r.actions)
