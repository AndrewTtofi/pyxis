"""Optional growth lever: a second counter at a high-footfall spot, chosen with city data.

Where each spot is and when it trades come from Nicosia Municipality open data (squares and
municipal markets, data.gov.cy, CC BY 4.0); on city-event days the footfall uses the street's
city footfall index (the same sample data as Smart Nicosia). Passers-by, capture rate, ticket,
pitch fee, staffing and fit-out are sample assumptions in api/data/nicosia_locations.json.

Pure apart from reading the data files. The lever is OFF by default, so the growth plan's demo
numbers never change unless the owner switches it on.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from app.data import load_data
from app.signals import nicosia_open_data as od

LIVE_FROM_MONTH = 1  # 0-based month index: trading starts in month 2 (pitch permit + fit-out)


@dataclass(frozen=True)
class Spot:
    id: str
    name: str
    name_el: str
    when: str
    when_el: str
    place: str  # the open-data name (Greek, as published)
    lat: float | None
    lon: float | None
    url: str | None
    dataset: str
    street_id: str | None
    days: str  # weekends | wednesdays | mon_sat
    passers_per_day: int
    capture_rate: float
    ticket_cents: int
    pitch_month_cents: int
    staff_day_cents: int
    fitout_cents: int


def default_id() -> str:
    return load_data("nicosia_locations.json")["default"]


def spots() -> list[Spot]:
    data = load_data("nicosia_locations.json")
    city = od.open_data()
    out = []
    for row in data["locations"]:
        ref = row["open_data"]
        hit = od.find(ref["dataset"], ref["name_el"], city) or {}
        out.append(
            Spot(
                id=row["id"],
                name=row["name"],
                name_el=row["name_el"],
                when=row["when"],
                when_el=row["when_el"],
                place=ref["name_el"],
                lat=hit.get("lat"),
                lon=hit.get("lon"),
                url=hit.get("url"),
                dataset=ref["dataset"],
                street_id=row.get("street_id"),
                days=row["days"],
                passers_per_day=row["passers_per_day"],
                capture_rate=row["capture_rate"],
                ticket_cents=row["ticket_cents"],
                pitch_month_cents=row["pitch_month_cents"],
                staff_day_cents=row["staff_day_cents"],
                fitout_cents=row["fitout_cents"],
            )
        )
    return out


def spot(spot_id: str) -> Spot | None:
    return next((s for s in spots() if s.id == spot_id), None)


def trades_on(s: Spot, d: date) -> bool:
    wd = d.weekday()
    if s.days == "weekends":
        return wd >= 5
    if s.days == "wednesdays":
        return wd == 2
    return wd <= 5  # mon_sat


def event_index() -> dict[str, list[tuple[date, date, int]]]:
    """Per street: the city events' footfall index on that street (sample city data)."""
    footfall = load_data("nicosia_footfall.json")["events"]
    meta = load_data("nicosia_city.json")["event_meta"]
    out: dict[str, list[tuple[date, date, int]]] = {}
    for ev in footfall:
        for street, idx in meta.get(ev["id"], {}).get("streets", {}).items():
            out.setdefault(street, []).append(
                (date.fromisoformat(ev["start"]), date.fromisoformat(ev["end"]), idx)
            )
    return out


def day_index(s: Spot, d: date, events: dict[str, list[tuple[date, date, int]]]) -> float:
    level = 1.0
    for start, end, idx in events.get(s.street_id or "", []):
        if start <= d <= end:
            level *= idx / 100
    return level


def month_sales(s: Spot, month_start: date, events: dict) -> tuple[int, int]:
    """(extra sales, trading days) in one calendar month."""
    dim = calendar.monthrange(month_start.year, month_start.month)[1]
    sales = 0.0
    days = 0
    for i in range(dim):
        d = month_start + timedelta(days=i)
        if not trades_on(s, d):
            continue
        days += 1
        sales += s.passers_per_day * day_index(s, d, events) * s.capture_rate * s.ticket_cents
    return round(sales), days


def counter_months(s: Spot, starts: list[date], margin: float) -> tuple[list[int], list[int]]:
    """Extra cash per month (sales at the margin − pitch fee − staffing) and sales per month."""
    events = event_index()
    cash, sales = [], []
    for i, ms in enumerate(starts):
        if i < LIVE_FROM_MONTH:
            cash.append(0)
            sales.append(0)
            continue
        extra, days = month_sales(s, ms, events)
        cash.append(round(extra * margin) - s.pitch_month_cents - days * s.staff_day_cents)
        sales.append(extra)
    return cash, sales
