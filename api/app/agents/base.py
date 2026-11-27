"""Agent framework: agents draft proposals; nothing runs until the owner approves.

Flow: propose -> (owner) approve -> execute -> audit. Each draft carries the plan
adjustments it would make, so the orchestrator can simulate its effect on the cash gap
before showing it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings
from app.forecast.engine import Adjustments, Forecast
from app.forecast.service import Inputs
from app.integrations.bank.base import BankClient
from app.integrations.jinius.base import JiniusClient


@dataclass
class AdjustmentSpec:
    kind: str  # bill_date | collection | financing | vat_reserve
    ref_id: str | None = None
    on_date: date | None = None
    amount_cents: int = 0
    label: str = ""


@dataclass
class Draft:
    agent: str
    kind: str
    dedupe_key: str
    title: str
    title_el: str
    rationale: str
    rationale_el: str
    payload: dict[str, Any] = field(default_factory=dict)
    adjustments: list[AdjustmentSpec] = field(default_factory=list)


@dataclass
class Context:
    db: Session
    settings: Settings
    bank: BankClient
    jinius: JiniusClient
    subscription_id: str
    inputs: Inputs
    adjustments: Adjustments  # currently active (approved) plan
    forecast: Forecast  # forecast under the active plan
    # invoice_id -> JCC pay link (registered before the agents run; see integrations/jcc)
    pay_links: dict[str, str] = field(default_factory=dict)


class Agent:
    name: str = "agent"

    def propose(self, ctx: Context) -> list[Draft]:  # pragma: no cover - interface
        raise NotImplementedError

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Side effects beyond plan adjustments (send a reminder, submit a payment run...)."""
        return {}
