"""Assistant answers for smart loans (app/loans): "Can I get a loan for a €2,500 laptop?",
"Μπορώ να πάρω δάνειο για…", "pre-approve me", "how's my loan application?".

Read only: the quote is worked out without saving and without sharing anything. Applying needs the
consent screen on the loans page (it lists exactly what is shared), so the reply links there.
Accepting a decided offer is a call action the customer confirms (`POST
/loans/applications/{id}/accept`, in the panel's allow-list); that endpoint audits.
"""

from __future__ import annotations

from urllib.parse import urlencode

from app.assistant.intents import Intent
from app.assistant.tools import Ctx, ToolResult, call, item, list_card, metric, nav
from app.loans import service as loans
from app.partner import store


def loans_page(ctx: Ctx) -> str:
    return "/personal/loans" if ctx.workspace == "personal" else "/loans"


def quote_href(ctx: Ctx, purpose: str, amount_cents: int) -> str:
    return f"{loans_page(ctx)}?{urlencode({'purpose': purpose, 'amount': amount_cents})}"


def _answer(intent: str, reply: str, r: ToolResult | None = None):
    from app.assistant.rules_engine import Answer  # lazy: rules_engine imports this module

    return Answer(intent, reply, r.cards if r else [], r.actions if r else [], [])


async def loan_quote_tool(ctx: Ctx, purpose: str, amount_cents: int) -> ToolResult:
    """Affordability first, the Bank of Cyprus options and the risk grade (nothing saved)."""
    q = await loans.make_quote(ctx.db, ctx.bank, ctx.jinius, workspace=ctx.workspace,  # type: ignore[arg-type]
                               purpose=purpose, amount_cents=amount_cents, save=False)  # fmt: skip
    best = next(o for o in q.options if o.id == q.recommended_option_id)
    a = q.affordability
    data = {
        "purpose": purpose, "amount_cents": amount_cents, "cash_verdict": a.cash_verdict,
        "recommend": a.recommend, "headline": ctx.t(a.headline_en, a.headline_el),
        "detail": ctx.t(a.detail_en, a.detail_el), "grade": best.risk.grade,
        "submittable": best.risk.submittable,
        "risk_headline": ctx.t(best.risk.headline_en, best.risk.headline_el),
        "best_option": {"product": ctx.t(best.product_en, best.product_el),
                        "monthly_cents": best.monthly_cents, "term_months": best.term_months,
                        "apr": best.apr, "total_interest_cents": best.total_interest_cents},
        "improve": best.risk.improve_el if ctx.lang == "el" else best.risk.improve_en,
        "free_fixes": len(a.free_fixes),
    }  # fmt: skip
    cards = [
        metric(ctx.t(f"Cash-flow risk grade {best.risk.grade}",
                     f"Βαθμός κινδύνου ταμειακών ροών {best.risk.grade}"),
               best.monthly_cents, tone="good" if best.risk.grade in "AB" else "warn"),
        list_card(ctx.t("Bank of Cyprus options (indicative)",
                        "Επιλογές Τράπεζας Κύπρου (ενδεικτικά)"),
                  [item(ctx.t(o.product_en, o.product_el),
                        ctx.t(f"{o.term_months} months · grade {o.risk.grade}",
                              f"{o.term_months} μήνες · βαθμός {o.risk.grade}"),
                        o.monthly_cents) for o in q.options]),
    ]  # fmt: skip
    actions = []
    if best.risk.submittable:
        actions.append(nav(ctx.t("Get pre-approved", "Προέγκριση"),
                           quote_href(ctx, purpose, amount_cents)))  # fmt: skip
    if a.free_fixes:
        actions.append(nav(ctx.t("See the free fixes", "Δείτε τις δωρεάν κινήσεις"),
                           a.free_fixes[0].href))  # fmt: skip
    return ToolResult(data, cards, actions)


def loan_status_tool(ctx: Ctx) -> ToolResult:
    """The customer's applications on this side and their status; accept a decided offer."""
    loans.settle_due(ctx.db)
    items = store.list_items(ctx.db, loans.PARTNER, loans.KIND, workspace=ctx.workspace)
    apps = [loans.app_out(i) for i in items[:5]]
    data = {"applications": [
        {"ref": x["ref"], "purpose": x["purpose"], "amount_cents": x["amount_cents"],
         "status": x["status"], "status_text": ctx.t(x["status_en"], x["status_el"]),
         "decision": x["decision"], "can_accept": x["can_accept"]} for x in apps]}  # fmt: skip
    cards = []
    if apps:
        cards.append(list_card(ctx.t("Your loan applications", "Οι αιτήσεις δανείου σας"), [
            item(f"{x['purpose']} · {x['ref']}", ctx.t(x["status_en"], x["status_el"]),
                 x["amount_cents"]) for x in apps]))  # fmt: skip
    actions = []
    for x in apps:
        if x["can_accept"]:
            d = x["decision"]
            actions.append(call(
                ctx.t(f"Accept {ctx.eur(d['amount_cents'])} over {d['term_months']} months",
                      f"Αποδοχή {ctx.eur(d['amount_cents'])} σε {d['term_months']} μήνες"),
                f"/loans/applications/{x['id']}/accept",
                ctx.t("Accepted: it's in your plan", "Αποδεκτή: είναι στο πλάνο σας"),
                body={"amount_cents": d["amount_cents"]}))  # fmt: skip
            break
    actions.append(nav(ctx.t("Open loans", "Άνοιγμα δανείων"), loans_page(ctx)))
    return ToolResult(data, cards, actions)


# ---- Rules-engine handlers ------------------------------------------------------------------
def _purpose(ctx: Ctx, it: Intent) -> str:
    found = it.slots.get("item")
    if found:
        return ctx.t(found[0], found[1])
    return ctx.t("Purchase", "Αγορά")


async def loan_quote(ctx: Ctx, it: Intent):
    amount = it.slots.get("amount_cents")
    purpose = _purpose(ctx, it)
    if not amount and ctx.workspace == "business":
        # "Pre-approve me" on the business side: the growth plan's equipment loan (the oven).
        from app.growth.plan import Assumptions
        from app.routers import growth as growth_router

        plan = await growth_router._plan(ctx.db, ctx.bank, ctx.jinius, Assumptions())
        amount = plan.loan.amount_cents
        purpose = ctx.t("Deck oven", "Φούρνος")
    if not amount:
        return _answer("loan_quote", ctx.t(
            'What is it for and how much? For example: "Can I get a loan for a €2,500 laptop?"',
            "Για τι και πόσο; Για παράδειγμα: «Μπορώ να πάρω δάνειο για laptop 2.500 ευρώ;»"))  # fmt: skip
    r = await loan_quote_tool(ctx, purpose, amount)
    d = r.data
    o = d["best_option"]
    parts = [d["headline"], d["detail"]]
    parts.append(ctx.t(
        f"Best Bank of Cyprus option: {o['product']}, {ctx.eur(o['monthly_cents'])} a month. "
        f"Risk grade {d['grade']}: {d['risk_headline']}",
        f"Καλύτερη επιλογή Τράπεζας Κύπρου: {o['product']}, {ctx.eur(o['monthly_cents'])} τον "
        f"μήνα. Βαθμός κινδύνου {d['grade']}: {d['risk_headline']}"))  # fmt: skip
    if not d["submittable"]:
        parts.append(" ".join(d["improve"][:2]))
    elif d["recommend"] != "cash":
        parts.append(ctx.t(
            "Nothing goes to the bank until you consent on the next screen, which lists exactly "
            "what is shared.",
            "Τίποτα δεν πηγαίνει στην τράπεζα μέχρι να συναινέσετε στην επόμενη οθόνη, που δείχνει "
            "ακριβώς τι κοινοποιείται."))  # fmt: skip
    return _answer("loan_quote", " ".join(parts), r)


async def loan_status(ctx: Ctx, it: Intent):
    r = loan_status_tool(ctx)
    apps = r.data["applications"]
    if not apps:
        reply = ctx.t(
            'You have no loan applications yet. Ask me, for example, "Can I get a loan for a '
            '€2,500 laptop?"',
            "Δεν έχετε ακόμα αιτήσεις δανείου. Ρωτήστε με, για παράδειγμα, «Μπορώ να πάρω δάνειο "
            "για laptop 2.500 ευρώ;»",
        )
        return _answer("loan_status", reply, r)
    x = apps[0]
    reply = ctx.t(f"{x['purpose']} ({x['ref']}): {x['status_text']}",
                  f"{x['purpose']} ({x['ref']}): {x['status_text']}")  # fmt: skip
    if x["can_accept"]:
        reply += ctx.t(" Accepting adds the repayments to your plan.",
                       " Με την αποδοχή οι δόσεις μπαίνουν στο πλάνο σας.")  # fmt: skip
    return _answer("loan_status", reply, r)


HANDLERS = {"loan_quote": loan_quote, "loan_status": loan_status}
