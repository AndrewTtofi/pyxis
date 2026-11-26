"""Compliance agent: flags VAT deadlines and estimates the amount due (RegTech)."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.agents.base import AdjustmentSpec, Agent, Context, Draft
from app.agents.text import day, eur, pct


class ComplianceAgent(Agent):
    name = "compliance"

    def propose(self, ctx: Context) -> list[Draft]:
        vat = ctx.forecast.vat
        if not vat:
            return []
        due = date.fromisoformat(vat["due"])
        amount = vat["amount_cents"]
        rate = vat["effective_rate"] * 100
        days_left = (due - ctx.inputs.today).days
        return [
            Draft(
                agent=self.name,
                kind="compliance.vat_reserve",
                dedupe_key=f"compliance:vat:{vat['period']}",
                title=f"Set aside {eur(amount)} for VAT due {day(due)}",
                title_el=f"Δέσμευση {eur(amount, 'el')} για ΦΠΑ έως {day(due, 'el')}",
                rationale=(
                    f"Your {vat['period']} VAT return and payment are due in {days_left} days. "
                    f"The estimate uses your effective rate over the last quarters ({pct(rate)}) on "
                    f"{eur(vat['revenue_cents'])} of sales this quarter. Tameio will remind you a week before."
                ),
                rationale_el=(
                    f"Η δήλωση και η πληρωμή ΦΠΑ για το {vat['period']} λήγουν σε {days_left} μέρες. "
                    f"Η εκτίμηση βασίζεται στον πραγματικό σας συντελεστή των τελευταίων τριμήνων "
                    f"({pct(rate, 'el')}) επί πωλήσεων {eur(vat['revenue_cents'], 'el')} αυτό το τρίμηνο. "
                    f"Το Tameio θα σας το θυμίσει μία εβδομάδα πριν."
                ),
                payload={**vat, "days_left": days_left},
                adjustments=[
                    AdjustmentSpec("vat_reserve", vat["period"], due, amount, "VAT reserve")
                ],
            )
        ]

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"reserved_cents": payload["amount_cents"], "reminder_on": payload["due"]}
