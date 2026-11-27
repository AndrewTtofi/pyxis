"""Assistant answers for docs/ideas.md B1, B2, B4 and J1 (rules engine).

Like the rest of the assistant they read and prepare; the buttons call the same endpoints the
pages use (`/banking/...`, `/personal/...`), which run the funds check and audit themselves.
Installed into `rules_engine.HANDLERS` by `install()`; two existing answers get one extra line:
"who owes me?" mentions the Jinius e-invoice for a slow public customer (J1), and "how are my
goals?" offers a standing order for a goal that has none (B1).
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.agents import banking, orchestrator
from app.assistant import tools
from app.assistant.intents import Intent
from app.assistant.tools import Ctx, ToolResult
from app.personal import engine as personal


async def _business_ctx(ctx: Ctx):
    return await orchestrator.build_context(ctx.db, ctx.bank, ctx.jinius, ctx.conn.subscription_id)


def _ans(intent: str, reply: str, cards=None, actions=None):
    from app.assistant.rules_engine import Answer

    return Answer(intent=intent, reply=reply, cards=cards or [], actions=actions or [])


# ---- J1 ----------------------------------------------------------------------------------
async def einvoice_tool(ctx: Ctx) -> ToolResult:
    bctx = await _business_ctx(ctx)
    drafts = banking.einvoice_drafts(bctx)
    data = {"suggestions": [{k: v for k, v in d.payload.items()} for d in drafts]}
    actions = [
        tools.call(
            ctx.t(
                f"Send invoice {d.payload['invoice_number']} through Jinius",
                f"Αποστολή τιμολογίου {d.payload['invoice_number']} μέσω Jinius",
            ),
            f"/banking/einvoice/{d.payload['invoice_id']}",
            ctx.t("Sent through Jinius", "Στάλθηκε μέσω Jinius"),
            body={"amount_cents": d.payload["amount_cents"]},
        )
        for d in drafts[:3]
    ]
    actions.append(tools.nav(ctx.t("See invoices", "Δείτε τα τιμολόγια"), "/invoices"))
    return ToolResult(data, [], actions)


def _einvoice_line(ctx: Ctx, s: dict) -> str:
    when = date.fromisoformat(s["einvoice_date"])
    sooner = s.get("days_sooner")
    return ctx.t(
        f"{s['customer']} is a public body and usually pays {s['usual_delay_days']} days late. "
        f"Public bodies pay Jinius e-invoices within 20 days, so sending invoice "
        f"{s['invoice_number']} ({ctx.eur(s['amount_cents'])}) through Jinius should bring it in "
        f"by {ctx.day(when)}" + (f", {sooner} days sooner." if sooner else "."),
        f"Το {s['customer']} είναι δημόσιος φορέας και συνήθως πληρώνει με "
        f"{s['usual_delay_days']} μέρες καθυστέρηση. Οι δημόσιοι φορείς εξοφλούν τα "
        f"ηλεκτρονικά τιμολόγια Jinius μέσα σε 20 μέρες, οπότε αν στείλετε το τιμολόγιο "
        f"{s['invoice_number']} ({ctx.eur(s['amount_cents'])}) μέσω Jinius θα πληρωθεί έως "
        f"{ctx.day(when)}" + (f", {sooner} μέρες νωρίτερα." if sooner else "."),
    )


async def _einvoice(ctx: Ctx, it: Intent):
    r = await einvoice_tool(ctx)
    found = r.data["suggestions"]
    if not found:
        reply = ctx.t(
            "No public-sector customer is paying slowly right now, so there's nothing to send "
            "through Jinius e-invoicing.",
            "Κανένας δημόσιος φορέας δεν καθυστερεί αυτή τη στιγμή, οπότε δεν χρειάζεται "
            "αποστολή μέσω ηλεκτρονικής τιμολόγησης Jinius.",
        )
    else:
        reply = " ".join(_einvoice_line(ctx, s) for s in found[:2])
        reply += " " + ctx.t("Tap below to send it.", "Πατήστε παρακάτω για αποστολή.")
    return _ans("einvoice", reply, r.cards, r.actions)


# ---- B2 business: electricity and water ----------------------------------------------------
async def _utility_bills(ctx: Ctx, it: Intent):
    bctx = await _business_ctx(ctx)
    bills = banking.utility_bills(bctx)
    due = [b for b in bills if b["status"] == "due"]
    if not bills:
        reply = ctx.t(
            "No electricity or water bill is due in the next 30 days.",
            "Δεν λήγει λογαριασμός ρεύματος ή νερού τις επόμενες 30 μέρες.",
        )
        return _ans("utility_bills", reply)
    items = [
        tools.item(
            b["biller_name"] if ctx.lang == "en" else b["label_el"],
            ctx.t(
                f"due {ctx.day(b['due_date'])}" + (" · paid" if b["status"] == "paid" else ""),
                f"λήγει {ctx.day(b['due_date'])}"
                + (" · πληρώθηκε" if b["status"] == "paid" else ""),
            ),
            b["amount_cents"],
        )
        for b in bills
    ]
    if due:
        first = due[0]
        reply = ctx.t(
            f"{len(due)} utility bill{'s' if len(due) > 1 else ''} to pay: the first is "
            f"{first['biller_name']}, {ctx.eur(first['amount_cents'])} on "
            f"{ctx.day(first['due_date'])}. Pyxis can pay it with Bank of Cyprus on the due date, "
            f"after checking the account covers it.",
            f"{len(due)} {'λογαριασμοί' if len(due) > 1 else 'λογαριασμός'} κοινής ωφέλειας "
            f"προς πληρωμή: ο πρώτος είναι {first['label_el']}, {ctx.eur(first['amount_cents'])} "
            f"στις {ctx.day(first['due_date'])}. Η Pyxis μπορεί να τον πληρώσει μέσω Τράπεζας "
            f"Κύπρου την ημέρα λήξης, αφού ελέγξει ότι ο λογαριασμός τον καλύπτει.",
        )
    else:
        reply = ctx.t(
            "Your electricity and water bills for the next 30 days are already paid.",
            "Οι λογαριασμοί ρεύματος και νερού των επόμενων 30 ημερών έχουν ήδη πληρωθεί.",
        )
    actions = [
        tools.call(
            ctx.t(
                f"Pay {b['biller_name']} {ctx.eur(b['amount_cents'])}",
                f"Πληρωμή {b['label_el']} {ctx.eur(b['amount_cents'])}",
            ),
            f"/banking/utilities/{b['bill_id']}/pay",
            ctx.t("Paid with Bank of Cyprus", "Πληρώθηκε μέσω Τράπεζας Κύπρου"),
            body={"amount_cents": b["amount_cents"]},
        )
        for b in due[:3]
    ]
    actions.append(tools.nav(ctx.t("See bills", "Δείτε τους λογαριασμούς"), "/invoices"))
    card = tools.list_card(ctx.t("Utility bills", "Λογαριασμοί κοινής ωφέλειας"), items)
    return _ans("utility_bills", reply, [card], actions)


# ---- B4: payroll ---------------------------------------------------------------------------
async def _payroll(ctx: Ctx, it: Intent):
    bctx = await _business_ctx(ctx)
    drafts = banking.payroll_drafts(bctx)
    if not drafts:
        reply = ctx.t(
            "No payroll is due in the next month that Pyxis hasn't already sent.",
            "Δεν υπάρχει μισθοδοσία τον επόμενο μήνα που να μην έχει ήδη σταλεί.",
        )
        return _ans("payroll", reply)
    parts = []
    actions = []
    for d in drafts[:2]:
        when = date.fromisoformat(d.payload["execution_date"])
        what = ctx.t(
            "13th salary" if d.payload["kind"] == "13th" else "monthly salaries",
            "13ος μισθός" if d.payload["kind"] == "13th" else "μηνιαίοι μισθοί",
        )
        parts.append(
            ctx.t(
                f"The {what} ({ctx.eur(d.payload['total_cents'])}, "
                f"{len(d.payload['lines'])} people) on {ctx.day(when)}.",
                f"{what.capitalize()} ({ctx.eur(d.payload['total_cents'])}, "
                f"{len(d.payload['lines'])} άτομα) στις {ctx.day(when)}.",
            )
        )
        actions.append(
            tools.call(
                ctx.t(f"Pay the {what} on {ctx.day(when)}", f"Πληρωμή: {what}, {ctx.day(when)}"),
                f"/banking/payroll/{when.isoformat()}",
                ctx.t("Payroll sent", "Η μισθοδοσία στάλθηκε"),
                body={"amount_cents": d.payload["total_cents"]},
            )
        )
    reply = (
        ctx.t("Coming up: ", "Έρχονται: ")
        + " ".join(parts)
        + " "
        + ctx.t(
            "Pyxis can send each as one Bank of Cyprus payroll payment, one debit on your "
            "statement, after checking the account covers it.",
            "Η Pyxis μπορεί να στείλει την καθεμία ως μία πληρωμή μισθοδοσίας της Τράπεζας Κύπρου, "
            "με μία χρέωση στην κατάστασή σας, αφού ελέγξει ότι ο λογαριασμός την καλύπτει.",
        )
    )
    return _ans("payroll", reply, [], actions)


# ---- B2 personal: household bills ------------------------------------------------------------
async def _p_bills(ctx: Ctx, it: Intent):
    sc, state = ctx.personal()
    bills = personal.household_bills(sc, state) if sc.demo else []
    due = [b for b in bills if b["status"] == "due"]
    if not due:
        reply = ctx.t(
            "No household bill is waiting to be paid in the next 30 days.",
            "Κανένας λογαριασμός του σπιτιού δεν περιμένει πληρωμή τις επόμενες 30 μέρες.",
        )
        return _ans("p_bills", reply)
    first = due[0]
    reply = ctx.t(
        f"{len(due)} household bill{'s' if len(due) > 1 else ''} due in the next 30 days. The "
        f"next is {first['label']}, {ctx.eur(first['amount_cents'])} on "
        f"{ctx.day(first['due_date'])}. Pay it with Bank of Cyprus in one tap.",
        f"{len(due)} {'λογαριασμοί' if len(due) > 1 else 'λογαριασμός'} του σπιτιού λήγουν τις "
        f"επόμενες 30 μέρες. Ο επόμενος είναι {first['label_el']}, "
        f"{ctx.eur(first['amount_cents'])} στις {ctx.day(first['due_date'])}. Πληρώστε τον μέσω "
        f"Τράπεζας Κύπρου με ένα πάτημα.",
    )
    actions: list[dict[str, Any]] = [
        tools.call(
            ctx.t(
                f"Pay {b['label']} {ctx.eur(b['amount_cents'])}",
                f"Πληρωμή {b['label_el']} {ctx.eur(b['amount_cents'])}",
            ),
            f"/personal/bills/{b['bill_id']}/pay",
            ctx.t("Paid with Bank of Cyprus", "Πληρώθηκε μέσω Τράπεζας Κύπρου"),
            body={"amount_cents": b["amount_cents"]},
        )
        for b in due[:3]
    ]
    actions.append(tools.nav(ctx.t("Open overview", "Άνοιγμα επισκόπησης"), "/personal"))
    return _ans("p_bills", reply, [], actions)


# ---- Extra lines on existing answers ---------------------------------------------------------
def standing_order_action(ctx: Ctx, g: dict) -> dict:
    amount = max(1_000, g["monthly_needed_cents"])
    return tools.call(
        ctx.t(
            f"Put {ctx.eur(amount)} a month towards {g['name']}",
            f"{ctx.eur(amount)} τον μήνα για «{g['name']}»",
        ),
        f"/personal/goals/{g['id']}/standing-order",
        ctx.t("Standing order set up", "Η πάγια εντολή δημιουργήθηκε"),
        body={"amount_cents": amount},
    )


def install(handlers: dict[str, Any]) -> None:
    receivables, goals = handlers["receivables"], handlers["p_goals"]

    async def receivables_plus(ctx: Ctx, it: Intent):
        a = await receivables(ctx, it)
        try:
            r = await einvoice_tool(ctx)
        except Exception:  # noqa: BLE001 - the main answer stands on its own
            return a
        if r.data["suggestions"]:
            a.reply += " " + _einvoice_line(ctx, r.data["suggestions"][0])
            a.actions = [*r.actions[:1], *a.actions]
        return a

    async def goals_plus(ctx: Ctx, it: Intent):
        a = await goals(ctx, it)
        sc, state = ctx.personal()
        open_ = [g for g in personal.goals(sc, state) if not g.get("standing_order")]
        if open_ and open_[0]["monthly_needed_cents"] > 0:
            g = open_[0]
            a.reply += " " + ctx.t(
                f"Want it automatic? A monthly standing order of "
                f"{ctx.eur(max(1_000, g['monthly_needed_cents']))} keeps {g['name']} on track.",
                f"Θέλετε να γίνεται αυτόματα; Μια μηνιαία πάγια εντολή "
                f"{ctx.eur(max(1_000, g['monthly_needed_cents']))} κρατά τον στόχο "
                f"«{g['name']}» σε τροχιά.",
            )
            a.actions = [standing_order_action(ctx, g), *a.actions]
        return a

    handlers.update(
        {
            "receivables": receivables_plus,
            "p_goals": goals_plus,
            "einvoice": _einvoice,
            "utility_bills": _utility_bills,
            "payroll": _payroll,
            "p_bills": _p_bills,
        }
    )
