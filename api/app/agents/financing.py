"""Just-in-time financing: when a gap can't be avoided, offer a Bank of Cyprus working-capital
loan sized to cover it. The loan decision is mocked (canned approval) for the hackathon."""

from __future__ import annotations

import calendar
import math
from datetime import date, timedelta
from typing import Any

from app.agents.base import AdjustmentSpec, Agent, Context, Draft
from app.agents.text import day, eur

APR = 0.069  # indicative, mocked
TERM_MONTHS = 12


def monthly_instalment(principal_cents: int) -> int:
    r = APR / 12
    return round(principal_cents * r / (1 - (1 + r) ** -TERM_MONTHS))


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def repayment_specs(amount_cents: int, payout: date) -> list[AdjustmentSpec]:
    """Monthly repayments from one month after payout, so the forecast includes the loan's cost."""
    monthly = monthly_instalment(amount_cents)
    return [
        AdjustmentSpec(
            "financing_repayment",
            f"boc-loan-{n}",
            add_months(payout, n),
            -monthly,
            f"Bank of Cyprus loan repayment {n}/{TERM_MONTHS}",
        )
        for n in range(1, TERM_MONTHS + 1)
    ]


class FinancingAgent(Agent):
    name = "financing"

    def propose(self, ctx: Context) -> list[Draft]:
        f = ctx.forecast
        if f.gap_cents == 0 or f.first_negative_date is None:
            return []
        amount = int(math.ceil(f.gap_cents * 1.15 / 50_000) * 50_000)  # +15% buffer, €500 steps
        payout = max(
            ctx.inputs.today + timedelta(days=1), f.first_negative_date - timedelta(days=3)
        )
        monthly = monthly_instalment(amount)
        return [
            Draft(
                agent=self.name,
                kind="financing.offer",
                dedupe_key=f"financing:{amount}:{payout.isoformat()}",
                title=f"Bank of Cyprus can cover {eur(amount)} before {day(f.first_negative_date)}",
                title_el=(
                    f"Η Τράπεζα Κύπρου μπορεί να καλύψει {eur(amount, 'el')} "
                    f"πριν από τις {day(f.first_negative_date, 'el')}"
                ),
                rationale=(
                    f"Even with your plan you'd be {eur(f.gap_cents)} short on {day(f.lowest_date)}. "
                    f"A {eur(amount)} working-capital loan paid out on {day(payout)} keeps your account "
                    f"positive."
                ),
                rationale_el=(
                    f"Ακόμη και με το πλάνο σας θα λείπουν {eur(f.gap_cents, 'el')} στις "
                    f"{day(f.lowest_date, 'el')}. Ένα δάνειο κεφαλαίου κίνησης {eur(amount, 'el')} "
                    f"με εκταμίευση στις {day(payout, 'el')} κρατά τον λογαριασμό σας θετικό."
                ),
                payload={
                    "amount_cents": amount,
                    "payout_date": payout.isoformat(),
                    "gap_cents": f.gap_cents,
                    "gap_date": f.lowest_date.isoformat(),
                    "apr": APR,
                    "term_months": TERM_MONTHS,
                    "monthly_cents": monthly,
                    "product": "BoC working-capital loan",
                },
                adjustments=[
                    AdjustmentSpec(
                        "financing",
                        "boc-loan",
                        payout,
                        amount,
                        "Bank of Cyprus working-capital loan",
                    ),
                    *repayment_specs(amount, payout),
                ],
            )
        ]

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        # Mocked lending decision: canned approval (see the integrations table in README.md).
        return {
            "decision": "approved",
            "application_ref": f"BOC-WCL-{payload['payout_date'].replace('-', '')}",
            "amount_cents": payload["amount_cents"],
            "payout_date": payload["payout_date"],
            "monthly_cents": payload["monthly_cents"],
            "note": "Demo: lending decision is mocked",
        }
