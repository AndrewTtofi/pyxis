"""Smart Nicosia signal: city footfall adjusts the revenue forecast for retail and hospitality.

expected_uplift = (footfall_index / 100 - 1) * sector_elasticity
e.g. Christmas market (index 130) for a bakery (elasticity 0.6) -> +18% expected sales.
Data is a mocked sample (api/data/nicosia_footfall.json) until the open-data feed is wired in.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from app.data import load_data

SECTORS = {"bakery", "cafe", "retail", "restaurant", "hospitality"}


@dataclass
class Signal:
    id: str
    name: str
    name_el: str
    start: date
    end: date
    footfall_index: int
    uplift: float  # e.g. 0.18 for +18%


def signals_for(sector: str, city: str, start: date, end: date) -> list[Signal]:
    if city.lower() != "nicosia" or sector not in SECTORS:
        return []
    data = load_data("nicosia_footfall.json")
    elasticity = data["elasticity"].get(sector, data["elasticity"]["default"])
    out = []
    for e in data["events"]:
        s, f = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
        if f < start or s > end:
            continue
        uplift = round((e["footfall_index"] / 100 - 1) * elasticity, 3)
        out.append(Signal(e["id"], e["name"], e["name_el"], s, f, e["footfall_index"], uplift))
    return out


def daily_uplift(signals: list[Signal]) -> dict[date, float]:
    days: dict[date, float] = {}
    for sig in signals:
        d = sig.start
        while d <= sig.end:
            days[d] = days.get(d, 1.0) * (1 + sig.uplift)
            d += timedelta(days=1)
    return days
