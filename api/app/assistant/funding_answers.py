# ruff: noqa: E501  (bilingual prose templates)
"""Assistant answers for the funding advisor (app/funding) and guided plans (app/plans_guided):
"Should I pay cash for the oven?", «να πληρώσω τον φούρνο μετρητά;», "Can I hire someone?",
«μπορώ να προσλάβω κάποιον;», "How do I grow without running out of cash?", "What's next?",
«ποιο είναι το επόμενο βήμα;».

Read only: the comparison is worked out without saving. Accepting Pyxis's advice is a call action
the owner confirms (`POST /funding/accept`, in the panel's allow-list), which audits; ticking a plan
step off is `POST /plans/{id}/steps/{step}/complete`, also confirmed and audited.
"""

from __future__ import annotations

from datetime import date
from urllib.parse import urlencode

from app.assistant.intents import Intent
from app.assistant.tools import Ctx, ToolResult, call, item, list_card, metric, nav
from app.funding import engine as E
from app.funding import service as funding
from app.funding import steps as funding_steps  # noqa: F401 - registers the automatic checks
from app.plans_guided import service as guided


def _answer(intent: str, reply: str, r: ToolResult | None = None):
    from app.assistant.rules_engine import Answer  # lazy: rules_engine imports this module

    return Answer(intent, reply, r.cards if r else [], r.actions if r else [], [])


def _two_lines(ctx: Ctx, c: E.Comparison) -> dict:
    return {
        "type": "forecast",
        "points": [{"date": p.date.isoformat(), "balance_cents": p.cash_cents,
                    "with_change_cents": p.loan_cents} for p in c.path],
        "labels": [ctx.t("Pay cash", "Μετρητά"), ctx.t("Borrow, keep your cash", "Δάνειο, κρατάτε τα μετρητά")],
    }  # fmt: skip


async def funding_tool(
    ctx: Ctx,
    purchase: str = "oven",
    label: str | None = None,
    amount_cents: int | None = None,
    on: date | None = None,
) -> ToolResult:
    """Cash or loan, side by side over 12 months, with Pyxis's honest recommendation."""
    c = await funding.compare(ctx.db, ctx.bank, ctx.jinius, purchase=purchase, label=label,
                              amount_cents=amount_cents, on=on, lang=ctx.lang)  # fmt: skip
    h = c.hire
    data = {
        "purchase": c.purchase, "recommendation": c.recommendation,
        "headline": ctx.t(c.headline, c.headline_el), "reason": ctx.t(c.reason, c.reason_el),
        "for_you": ctx.t(c.for_you, c.for_you_el), "for_bank": ctx.t(c.for_bank, c.for_bank_el),
        "net_vs_cash_cents": c.net_vs_cash_cents, "bank_interest_cents": c.bank_interest_cents,
        "cash": {"lowest_cents": c.cash.lowest_cents, "lowest_date": c.cash.lowest_date.isoformat(),
                 "year_end_cents": c.cash.year_end_cents, "hire_month": c.cash.hire_month,
                 "blocks": c.cash.blocks_el if ctx.lang == "el" else c.cash.blocks},
        "loan": {"lowest_cents": c.loan.lowest_cents, "year_end_cents": c.loan.year_end_cents,
                 "owed_cents": c.loan.owed_cents, "hire_month": c.loan.hire_month,
                 "monthly_cents": c.loan_terms.monthly_cents, "term_months": c.loan_terms.term_months,
                 "apr": c.loan_terms.apr, "total_interest_cents": c.loan_terms.total_interest_cents,
                 "grade": c.loan_terms.grade},
        "best_use": c.best_use,
        "uses": [{"id": u.id, "value_cents": u.value_cents, "detail": ctx.t(u.detail, u.detail_el)} for u in c.uses],
        "hire": {"start": h.start.isoformat() if h and h.start else None,
                 "pays_for_itself": h.pays_for_itself if h else False,
                 "month_cost_cents": h.cost.month_cents if h else None,
                 "payback_months": h.payback_months if h else None} if h else None,
    }  # fmt: skip
    cards = [
        metric(ctx.t("Lowest point if you pay cash", "Χαμηλότερο σημείο με μετρητά"),
               c.cash.lowest_cents, c.cash.lowest_date, tone="bad" if c.cash.lowest_cents < 0 else "warn"),
        metric(ctx.t("Lowest point if you borrow", "Χαμηλότερο σημείο με δάνειο"),
               c.loan.lowest_cents, c.loan.lowest_date, tone="bad" if c.loan.lowest_cents < 0 else "good"),
        metric(ctx.t(f"Loan: a month for {c.loan_terms.term_months} months", f"Δάνειο: τον μήνα για {c.loan_terms.term_months} μήνες"),
               c.loan_terms.monthly_cents),
        _two_lines(ctx, c),
        list_card(ctx.t("What the kept cash can do", "Τι μπορούν να κάνουν τα μετρητά"),
                  [item(ctx.t(u.title, u.title_el), ctx.t(u.detail, u.detail_el), u.value_cents or None)
                   for u in c.uses if u.value_cents or u.id == "hire"]),
    ]  # fmt: skip
    actions = []
    if c.recommendation == "loan":
        body = {"purchase": c.purchase["key"], "amount_cents": c.purchase["amount_cents"]}
        if c.purchase["key"] != "oven":
            body |= {"label": c.purchase["label"], "date": c.purchase["date"]}
        actions.append(call(ctx.t("Yes, make me a plan", "Ναι, φτιάξε μου πλάνο"), "/funding/accept",
                            ctx.t("Plan ready: first step, get pre-approved", "Το πλάνο είναι έτοιμο: πρώτο βήμα η προέγκριση"),
                            body=body))  # fmt: skip
        actions.append(nav(ctx.t("Get pre-approved", "Προέγκριση"), c.pre_approve_href))
    else:
        actions.append(
            nav(
                ctx.t("Pay from cash", "Πληρωμή από μετρητά"),
                "/inventory" if c.purchase["key"] == "oven" else "/afford",
            )
        )
    actions.append(
        nav(
            ctx.t("See cash or loan", "Μετρητά ή δάνειο"),
            "/funding"
            if c.purchase["key"] == "oven"
            else "/funding?"
            + urlencode(
                {
                    "purchase": "custom",
                    "label": c.purchase["label"],
                    "amount": c.purchase["amount_cents"],
                }
            ),
        )
    )
    return ToolResult(data, cards, actions)


async def hire_tool(
    ctx: Ctx, salary_cents: int | None = None, with_oven: bool = True
) -> ToolResult:
    """Can I hire a baker? Cost with Cyprus employer contributions, extra sales, payback."""
    out = await funding.hire(
        ctx.db, ctx.bank, ctx.jinius, salary_cents=salary_cents, with_oven=with_oven
    )
    h: E.HirePlan = out["hire"]
    c: E.Comparison = out["comparison"]
    data = {
        "headline": ctx.t(h.headline, h.headline_el), "detail": ctx.t(h.detail, h.detail_el),
        "salary_month_cents": h.cost.salary_month_cents, "employer_month_cents": h.cost.employer_month_cents,
        "month_cost_cents": h.cost.month_cents, "year_cost_cents": h.cost.year_cents,
        "gain_month_cents": h.gain_month_cents, "start": h.start.isoformat() if h.start else None,
        "payback_months": h.payback_months, "cash_needed_cents": h.cash_needed_cents,
        "year_net_cents": h.year_net_cents, "pays_for_itself": h.pays_for_itself,
        "combined_peak_pct": h.combined_peak_pct, "with_oven": h.with_oven,
        "oven_recommendation": c.recommendation,
        "oven_advice": ctx.t(c.headline, c.headline_el),
        "product": h.product, "payroll_after_cents": h.payroll_after_cents,
    }  # fmt: skip
    cards = [
        metric(ctx.t("A month, with social insurance", "Τον μήνα, με τις εισφορές"), h.cost.month_cents),
        metric(ctx.t("Extra cash he brings a month", "Επιπλέον μετρητά τον μήνα"), h.gain_month_cents, tone="good"),
        metric(ctx.t("Cash needed until he pays for himself", "Μετρητά μέχρι να βγάλει το κόστος του"),
               h.cash_needed_cents, tone="warn"),
        list_card(ctx.t("Can I hire? (indicative)", "Μπορώ να προσλάβω; (ενδεικτικά)"), [
            item(ctx.t("Gross salary", "Μικτός μισθός"), None, h.cost.salary_month_cents),
            item(ctx.t("Employer contributions", "Εργοδοτικές εισφορές"), ctx.t("Social insurance, GeSY, cohesion, redundancy, training", "Κοιν. ασφαλίσεις, ΓεΣΥ, συνοχή, πλεονασμός, κατάρτιση"), h.cost.employer_month_cents),
            item(ctx.t("13th salary (December)", "13ος μισθός (Δεκέμβριος)"), None, h.cost.thirteenth_cents),
            item(ctx.t("First full year: gain minus cost", "Πρώτος χρόνος: κέρδος μείον κόστος"), None, h.year_net_cents),
        ]),
    ]  # fmt: skip
    actions = [nav(ctx.t("See the hiring plan", "Το πλάνο πρόσληψης"), "/funding?view=hire")]
    if c.recommendation == "loan":
        actions.insert(0, call(ctx.t("Finance the oven and plan the hire", "Δάνειο για τον φούρνο και πλάνο πρόσληψης"),
                               "/funding/accept", ctx.t("Plan ready", "Το πλάνο είναι έτοιμο"),
                               body={"purchase": "oven", "amount_cents": c.purchase["amount_cents"]}))  # fmt: skip
    return ToolResult(data, cards, actions)


def plan_next_tool(ctx: Ctx) -> ToolResult:
    """The active guided plan's next step, with its button."""
    out = guided.next_out(ctx.db, "personal" if ctx.workspace == "personal" else "business")
    if out is None:
        return ToolResult({"plan": None})
    s = out["step"]
    data = {"plan": ctx.t(out["title"], out["title_el"]), "done": out["done"], "total": out["total"],
            "step": {"n": s["n"], "title": ctx.t(s["title"], s["title_el"]), "how": ctx.t(s["how"], s["how_el"]),
                     "who": ctx.t(s["who_label"], s["who_label_el"]), "due": s["due"]}}  # fmt: skip
    cards = [list_card(ctx.t(out["title"], out["title_el"]), [
        item(f"{st_n}. {ctx.t(st['title'], st['title_el'])}",
             ctx.t({"done": "Done", "ready": "Next", "locked": "Later"}[st["status"]],
                   {"done": "Έγινε", "ready": "Επόμενο", "locked": "Αργότερα"}[st["status"]]))
        for st_n, st in ((x["n"], x) for x in guided.plan_out(guided.get(ctx.db, out["plan_id"]))["steps"])])]  # fmt: skip
    actions = []
    a = s.get("action")
    if a and a.get("href"):
        actions.append(nav(ctx.t(a["label"], a["label_el"]), a["href"]))
    actions.append(
        call(
            ctx.t(f"Mark step {s['n']} done", f"Το βήμα {s['n']} έγινε"),
            f"/plans/{out['plan_id']}/steps/{s['id']}/complete",
            ctx.t("Done", "Έγινε"),
        )
    )
    actions.append(nav(ctx.t("Open the plan", "Το πλάνο"), "/plans"))
    return ToolResult(data, cards, actions)


# ---- Rules-engine handlers ------------------------------------------------------------------
def _purchase(it: Intent) -> tuple[str, str | None, int | None]:
    amount = it.slots.get("amount_cents")
    found = it.slots.get("item")
    if (
        amount and amount >= funding.MIN_PURCHASE_CENTS and not it.slots.get("oven")
    ):  # any big purchase
        return "custom", (found[0] if found else "Purchase"), amount
    return "oven", None, None


async def funding_handler(ctx: Ctx, it: Intent):
    if ctx.workspace == "personal":
        return _answer("funding", ctx.t("Cash or loan works on the business side: switch to Business and ask me again.",
                                        "Το «μετρητά ή δάνειο» είναι για την επιχείρηση: αλλάξτε σε Επιχείρηση και ρωτήστε με ξανά."))  # fmt: skip
    kind, label, amount = _purchase(it)
    r = await funding_tool(ctx, kind, label, amount)
    d = r.data
    parts = [d["headline"], d["reason"]]
    if d["cash"]["blocks"] and d["recommendation"] == "loan":
        parts.append(
            ctx.t("If you pay cash: ", "Αν πληρώσετε μετρητοίς: ") + d["cash"]["blocks"][0]
        )
    parts.append(f"{d['for_you']} {d['for_bank']}")
    if d["recommendation"] == "loan":
        parts.append(ctx.t("Tap below and I'll make you a step-by-step plan, starting with the pre-approval.",
                           "Πατήστε παρακάτω και θα σας φτιάξω πλάνο βήμα βήμα, ξεκινώντας από την προέγκριση."))  # fmt: skip
    return _answer("funding", " ".join(parts), r)


async def hire_handler(ctx: Ctx, it: Intent):
    if ctx.workspace == "personal":
        return _answer("hire", ctx.t("Hiring is planned on the business side: switch to Business and ask me again.",
                                     "Οι προσλήψεις σχεδιάζονται στην επιχείρηση: αλλάξτε σε Επιχείρηση και ρωτήστε με ξανά."))  # fmt: skip
    r = await hire_tool(
        ctx, it.slots.get("amount_cents") if (it.slots.get("amount_cents") or 0) >= 50_000 else None
    )
    d = r.data
    parts = [d["headline"], d["detail"]]
    if d["oven_recommendation"] == "loan" and d["pays_for_itself"]:
        parts.append(ctx.t("My advice: finance the oven so your cash can carry the first months of the hire.",
                           "Η συμβουλή μου: δάνειο για τον φούρνο, ώστε τα μετρητά σας να σηκώσουν τους πρώτους μήνες της πρόσληψης."))  # fmt: skip
    if d["product"]:
        parts.append(ctx.t(d["product"]["why"], d["product"]["why_el"]))
    return _answer("hire", " ".join(parts), r)


async def grow_cash_handler(ctx: Ctx, it: Intent):
    r = await funding_tool(ctx, "oven")
    d = r.data
    lead = ctx.t("Grow with the bank's money and keep your own cash as the safety net. ",
                 "Αναπτυχθείτε με τα χρήματα της τράπεζας και κρατήστε τα δικά σας μετρητά για ασφάλεια. ")  # fmt: skip
    if d["recommendation"] != "loan":
        lead = ctx.t(
            "First the free fixes, then grow from your own cash. ",
            "Πρώτα οι δωρεάν κινήσεις, μετά ανάπτυξη με τα δικά σας μετρητά. ",
        )
    return _answer("grow_cash", lead + f"{d['headline']} {d['reason']}", r)


async def plan_next_handler(ctx: Ctx, it: Intent):
    r = plan_next_tool(ctx)
    if r.data["plan"] is None:
        from app.assistant.rules_engine import HANDLERS

        return await HANDLERS["next_actions"](ctx, it)
    s = r.data["step"]
    reply = ctx.t(
        f"Next in “{r.data['plan']}” (step {s['n']} of {r.data['total']}): {s['title']}. {s['how']}",
        f"Επόμενο στο «{r.data['plan']}» (βήμα {s['n']} από {r.data['total']}): {s['title']}. {s['how']}",
    )
    return _answer("plan_next", reply, r)


HANDLERS = {"funding": funding_handler, "hire": hire_handler, "grow_cash": grow_cash_handler,
            "plan_next": plan_next_handler}  # fmt: skip
