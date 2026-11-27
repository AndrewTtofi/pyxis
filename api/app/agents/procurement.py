"""Procurement agent: compares what the business (and the owner) buys today with same-quality
offers and lists the cheaper ones. Its output is `GET /offers/savings`.

It never orders or pays, and it does not add proposals to `/agents/run` or the cash plan (that
would change the forecast and the demo numbers). A quote request goes to the new supplier through
Jinius Tenders only after the owner taps "Request a quote".
"""

from __future__ import annotations

from typing import Any

from app.agents.base import Agent, Context, Draft

ROLE = (
    "Finds cheaper suppliers of the same quality",
    "Βρίσκει φθηνότερους προμηθευτές ίδιας ποιότητας",
)
WATCHES = (
    "Supplier bills and recurring costs against marketplace offers",
    "Λογαριασμούς προμηθευτών και σταθερά έξοδα σε σύγκριση με τις προσφορές της αγοράς",
)
NEVER = (
    "Never orders or pays; asks for a quote only after you approve",
    "Δεν παραγγέλνει και δεν πληρώνει ποτέ· ζητά προσφορά μόνο αφού εγκρίνετε",
)


class ProcurementAgent(Agent):
    name = "procurement"

    def propose(self, ctx: Context) -> list[Draft]:
        return []  # its findings are cost cuts (/offers/savings), not cash-plan proposals

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        raise ValueError("The Procurement agent has no proposals to execute")
