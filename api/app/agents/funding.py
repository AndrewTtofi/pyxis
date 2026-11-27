# ruff: noqa: E501  (bilingual prose templates)
"""Funding agent: watches big purchases (the oven on Inventory and in the growth plan, "Can I afford
it?" checks of €1,000 and up) and hiring capacity, and proposes how to pay for them so the cash
keeps working: "Finance the oven and keep your cash to hire a baker".

It is worked out on request (Home's next moves, the Agents page, the assistant, `/funding`), never
inside `/agents/run`: its proposal carries no plan adjustments and is listed in the orchestrator's
OFF_PLAN_KINDS, so the dashboard plan, the February gap maths and "Approve all" are unchanged.
Approving it (`POST /funding/accept`) creates a guided plan whose first step is the Bank of Cyprus
pre-approval; nothing is borrowed or paid by the agent itself.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.agents.base import Agent, Context, Draft
from app.agents.text import eur
from app.funding.engine import Comparison, in_month

KIND = "funding.finance_and_hire"
ROLE = (
    "Advises how to pay for big purchases and hires, so your cash keeps working",
    "Συμβουλεύει πώς να πληρώσετε μεγάλες αγορές και προσλήψεις, ώστε τα μετρητά σας να δουλεύουν",
)


def draft_for(c: Comparison) -> Draft | None:
    """The proposal, only when Pyxis recommends borrowing (otherwise: pay cash, no proposal)."""
    if c.recommendation != "loan":
        return None
    p, lt, h = c.purchase, c.loan_terms, c.hire
    oven = p["key"] == "oven"
    what, what_el = (
        ("the oven", "τον φούρνο") if oven else (p["label"].lower(), p["label_el"].lower())
    )
    hire = bool(h and h.start and h.pays_for_itself and c.loan.hire_month)
    if hire and h and h.start:
        title = f"Finance {what} and keep your cash to hire a baker {in_month(h.start, 'en')}"
        title_el = f"Δάνειο για {what_el}, ώστε να προσλάβετε αρτοποιό {in_month(h.start, 'el')}"
    else:
        title = f"Finance {what} and keep your cash working"
        title_el = f"Δάνειο για {what_el}: τα μετρητά σας συνεχίζουν να δουλεύουν"
    return Draft(
        agent="funding",
        kind=KIND,
        dedupe_key=f"funding:{p['key']}:{p['amount_cents']}",
        title=title,
        title_el=title_el,
        rationale=f"{c.headline} {c.reason} {c.for_bank}",
        rationale_el=f"{c.headline_el} {c.reason_el} {c.for_bank_el}",
        payload={
            "purchase": p,
            "loan_amount_cents": lt.amount_cents,
            "monthly_cents": lt.monthly_cents,
            "net_vs_cash_cents": c.net_vs_cash_cents,
            "bank_interest_cents": c.bank_interest_cents,
            "hire_month": c.loan.hire_month,
            "best_use": c.best_use,
            "pre_approve_href": c.pre_approve_href,
            "summary": f"{eur(lt.monthly_cents)} a month · {eur(c.net_vs_cash_cents)} more by year end",
        },
        adjustments=[],  # never part of the cash plan's gap maths
    )


class FundingAgent(Agent):
    name = "funding"

    def propose(self, ctx: Context) -> list[Draft]:
        return []  # worked out on request (app/funding), never inside /agents/run

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        if kind != KIND:
            raise ValueError(f"The Funding agent can't run {kind}")
        from app.funding import service, steps

        c = await service.compare(
            ctx.db, ctx.bank, ctx.jinius,
            purchase=payload["purchase"]["key"],
            label=payload["purchase"].get("label"),
            amount_cents=payload["purchase"].get("amount_cents"),
            on=date.fromisoformat(payload["purchase"]["date"]),
        )  # fmt: skip
        row = steps.create(ctx.db, c, ctx.inputs.today)
        ctx.db.flush()
        return {"guided_plan_id": row.id, "next": c.pre_approve_href}
