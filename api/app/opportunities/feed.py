"""The mock Jinius opportunity feed (api/data/jinius_opportunities.json).

Each opportunity is a list of deliveries. Ingredients are bought `cost_lead_days` before each
delivery (`cost_pct` of its value) and the buyer pays `pay_after_days` after it, so the cash effect
is "money out first, money in later". Dates are offsets from the as-of date, so the story holds on
the pinned demo date and on a real one.
"""

from __future__ import annotations

import copy
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

from app.data import load_data

FILE = "jinius_opportunities.json"


@lru_cache
def _raw() -> dict[str, Any]:
    return load_data(FILE)


def spare_hours_week() -> int:
    """Kitchen hours a week the bakery has free beyond its usual work (mock profile)."""
    return int(_raw()["spare_hours_week"])


def ids() -> list[str]:
    return [o["id"] for o in _raw()["opportunities"]]


def build(today: date) -> list[dict[str, Any]]:
    """Every opportunity in the feed with absolute dates and totals."""
    out = []
    for raw in _raw()["opportunities"]:
        o = copy.deepcopy(raw)
        deliveries = [
            {
                "date": (today + timedelta(days=d["offset"])).isoformat(),
                "value_cents": int(d["value_cents"]),
                "pay_after_days": int(d["pay_after_days"]),
                "label": d["label"],
                "label_el": d["label_el"],
            }
            for d in o.pop("deliveries")
        ]
        value = sum(d["value_cents"] for d in deliveries)
        cost = sum(_cost(o, d["value_cents"]) for d in deliveries)
        o.update(
            deliveries=deliveries,
            received_on=(today + timedelta(days=o.pop("received_offset"))).isoformat(),
            expires_on=(today + timedelta(days=o.pop("expires_offset"))).isoformat(),
            value_cents=value,
            cost_cents=cost,
            margin_cents=value - cost,
            margin_pct=round((value - cost) * 100 / value, 1) if value else 0.0,
        )
        out.append(o)
    return out


def find(today: date, opp_id: str) -> dict[str, Any] | None:
    return next((o for o in build(today) if o["id"] == opp_id), None)


def _cost(o: dict[str, Any], value_cents: int) -> int:
    return round(value_cents * int(o["cost_pct"]) / 100)


def flows(o: dict[str, Any], payment_days: int | None = None) -> list[dict[str, Any]]:
    """The order's cash flows: ingredients out before each delivery, the buyer's payment after.
    `payment_days` (from the partner's approved terms) replaces the requested payment delay."""
    out = []
    for d in o["deliveries"]:
        when = date.fromisoformat(d["date"])
        days = payment_days if payment_days is not None else d["pay_after_days"]
        out.append(
            {
                "date": (when - timedelta(days=int(o["cost_lead_days"]))).isoformat(),
                "amount_cents": -_cost(o, d["value_cents"]),
                "kind": "cost",
                "label": f"{d['label']}: ingredients",
                "label_el": f"{d['label_el']}: πρώτες ύλες",
            }
        )
        out.append(
            {
                "date": (when + timedelta(days=days)).isoformat(),
                "amount_cents": d["value_cents"],
                "kind": "receipt",
                "label": f"{d['label']}: payment from {o['buyer']['name']}",
                "label_el": f"{d['label_el']}: πληρωμή από {o['buyer']['name']}",
            }
        )
    out.sort(key=lambda f: (f["date"], f["amount_cents"]))
    return out
