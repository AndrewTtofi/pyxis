# ruff: noqa: E501  (bilingual prose templates)
"""Roadworks policy simulator for Nicosia Municipality.

Pick a planned works item, move its dates, and compare "as planned" with "moved": how many
businesses on the affected streets would be below their cash buffer during the works, the euros
of sales at risk, and the bridge financing those businesses would need.

The street model is the same as the Municipality view (`GET /city/municipality`): a street's
share of businesses below their cash buffer = base rate + calendar pressure (January low season,
the VAT week, the 13th-salary week) − footfall change × sensitivity, clamped to 2–90%. Works
cut footfall on the streets they touch. Only street groups with at least k = 5 businesses are
shown or counted (k-anonymity). Data: the sample cohort (nicosia_city.json) and sample works
programme (nicosia_planned_works.json); car parks nearby are real (nicosia_open_data.json).
"""

from __future__ import annotations

import math
from datetime import date, timedelta

from pydantic import BaseModel

from app.data import load_data
from app.demo.scenario import SEASON
from app.signals import nicosia_open_data as od
from app.signals.smart_nicosia import Signal

BRIDGE_ACTIONS = ("city.roadworks_bridge.request", "city.roadworks_bridge.propose")


class Scenario(BaseModel):
    start: date
    end: date
    shift_weeks: int
    streets: int
    businesses: int
    below_buffer: int  # businesses below their cash buffer in the worst week of the works
    pushed_below: int  # of which only because of the works
    sales_at_risk_cents: int
    bridge_cents: int


class StreetResult(BaseModel):
    below_buffer: int
    pushed_below: int
    worst_pct: int
    sales_at_risk_cents: int
    bridge_cents: int


class StreetCompare(BaseModel):
    id: str
    name: str
    businesses: int
    is_your_street: bool
    footfall_index: int  # during the works (100 = normal)
    planned: StreetResult
    moved: StreetResult


class WorksItem(BaseModel):
    id: str
    name: str
    place: str
    start: date
    end: date
    streets: int  # visible streets touched
    businesses: int


class CarPark(BaseModel):
    name: str
    distance_m: int
    url: str | None


class Closure(BaseModel):
    """A real road closure reported on Waze (National Access Point, DATEX II, CC BY 4.0)."""

    street: str
    distance_m: int
    reported: str | None


class ShopOffer(BaseModel):
    product: str
    amount_cents: int
    term_months: int
    apr: float
    monthly_cents: int
    lost_sales_cents: int  # what the works take off the shop's expected sales (forecast)
    start: date
    end: date


class BridgeRequest(BaseModel):
    ref: str
    audience: str  # shop | street
    works_id: str
    shift_weeks: int
    amount_cents: int
    businesses: int
    at: str


class RoadworksOut(BaseModel):
    today: date
    lang: str
    sample: bool
    source: str
    k_min: int
    works: list[WorksItem]
    selected: str
    shift_min: int
    shift_max: int
    planned: Scenario
    moved: Scenario
    best: Scenario
    streets: list[StreetCompare]
    groups_hidden: int
    insight: str
    car_parks: list[CarPark]
    car_parks_source: dict[str, str | bool]
    closures: list[Closure]  # real Waze road closures near the works, today
    closures_total: int  # real Waze road closures inside Nicosia, today
    closures_source: dict[str, str | bool]
    shop_offer: ShopOffer | None
    requests: list[BridgeRequest]


def works_data() -> dict:
    return load_data("nicosia_planned_works.json")


def find_works(works_id: str) -> dict | None:
    return next((w for w in works_data()["works"] if w["id"] == works_id), None)


def round_up(cents: float, step: int) -> int:
    return int(math.ceil(cents / step) * step) if cents > 0 else 0


def _pick(row: dict, key: str, lang: str) -> str:
    return row.get(f"{key}_el", row[key]) if lang == "el" else row[key]


def street_result(
    st: dict,
    idx: int,
    start: date,
    end: date,
    others: list[tuple[date, date, int]],
    cohort: dict,
    vat_dues: list[date],
    weekly_takings: int,
    round_to: int,
) -> StreetResult:
    from app.routers.city import _pressure, week_footfall

    n = st["businesses"]
    peak = pushed = worst = 0
    ws = start
    while ws <= end:
        we = min(ws + timedelta(days=6), end)
        base = st["base_tight"] + _pressure(ws, we, cohort["pressure"], vat_dues)
        ff_without = week_footfall(ws, we, others)
        ff_with = week_footfall(ws, we, [*others, (start, end, idx)])
        share_without = min(0.9, max(0.02, base - (ff_without / 100 - 1) * st["sensitivity"]))
        share_with = min(0.9, max(0.02, base - (ff_with / 100 - 1) * st["sensitivity"]))
        tw, to = round(share_with * n), round(share_without * n)
        peak, pushed = max(peak, tw), max(pushed, tw - to)
        worst = max(worst, round(share_with * 100))
        ws = we + timedelta(days=1)
    lost = 0.0
    d = start
    while d <= end:
        lost += weekly_takings / 7 * SEASON[d.month] * (1 - idx / 100)
        d += timedelta(days=1)
    per_business = lost  # lost takings for one business on this street
    return StreetResult(
        below_buffer=peak,
        pushed_below=pushed,
        worst_pct=worst,
        sales_at_risk_cents=round(per_business * n),
        bridge_cents=peak * round_up(per_business, round_to),
    )


def _total(results: list[StreetResult], shown: list[dict], start: date, end: date, shift: int):
    return Scenario(
        start=start,
        end=end,
        shift_weeks=shift,
        streets=len(results),
        businesses=sum(s["businesses"] for s in shown),
        below_buffer=sum(r.below_buffer for r in results),
        pushed_below=sum(r.pushed_below for r in results),
        sales_at_risk_cents=sum(r.sales_at_risk_cents for r in results),
        bridge_cents=sum(r.bridge_cents for r in results),
    )


def simulate(
    today: date,
    signals: list[Signal],
    works_id: str,
    shift_weeks: int,
    lang: str,
    shop_offer: ShopOffer | None = None,
    requests: list[BridgeRequest] | None = None,
) -> RoadworksOut:
    from app.routers.city import visible

    data = works_data()
    city = load_data("nicosia_city.json")
    cohort = city["cohort"]
    k_min = int(cohort["k_min"])
    vat_dues = [date.fromisoformat(p["due"]) for p in load_data("vat_calendar.json")["periods"]]
    shown_all = {s["id"]: s for s in visible(cohort["streets"], k_min)}
    works = find_works(works_id)
    if works is None:
        raise KeyError(works_id)
    round_to = int(data["bridge"]["round_to_cents"])

    def others_for(street_id: str) -> list[tuple[date, date, int]]:
        out = []
        for sig in signals:
            if sig.id == works.get("signal_id"):
                continue  # this works item is the one being moved
            idx = city["event_meta"].get(sig.id, {}).get("streets", {}).get(street_id)
            if idx:
                out.append((sig.start, sig.end, idx))
        return out

    hit = [(sid, idx) for sid, idx in works["streets"].items() if idx < 100]
    shown = [(shown_all[sid], idx) for sid, idx in hit if sid in shown_all]
    hidden = len(hit) - len(shown)
    p_start, p_end = date.fromisoformat(works["start"]), date.fromisoformat(works["end"])

    def run(shift: int) -> tuple[Scenario, list[StreetResult]]:
        s, e = p_start + timedelta(weeks=shift), p_end + timedelta(weeks=shift)
        res = [
            street_result(
                st,
                idx,
                s,
                e,
                others_for(st["id"]),
                cohort,
                vat_dues,
                int(data["weekly_takings_cents"].get(st["id"], 0)),
                round_to,
            )
            for st, idx in shown
        ]
        return _total(res, [st for st, _ in shown], s, e, shift), res

    lo, hi = int(data["shift_weeks"]["min"]), int(data["shift_weeks"]["max"])
    # Never before today: the earliest allowed shift starts the works no earlier than next week.
    lo = max(lo, -((p_start - today).days // 7) + 1)
    shift = max(lo, min(hi, shift_weeks))
    planned, p_res = run(0)
    moved, m_res = run(shift)
    candidates = [run(k)[0] for k in range(lo, hi + 1)]
    best = min(
        candidates,
        key=lambda c: (c.below_buffer, c.bridge_cents, c.sales_at_risk_cents, abs(c.shift_weeks)),
    )

    your = city["shop"]["street_id"]
    streets = [
        StreetCompare(
            id=st["id"],
            name=_pick(st, "name", lang),
            businesses=st["businesses"],
            is_your_street=st["id"] == your,
            footfall_index=idx,
            planned=p_res[i],
            moved=m_res[i],
        )
        for i, (st, idx) in enumerate(shown)
    ]

    items = []
    for w in data["works"]:
        touched = [sid for sid, idx in w["streets"].items() if idx < 100 and sid in shown_all]
        items.append(
            WorksItem(
                id=w["id"],
                name=_pick(w, "name", lang),
                place=_pick(w, "place", lang),
                start=date.fromisoformat(w["start"]),
                end=date.fromisoformat(w["end"]),
                streets=len(touched),
                businesses=sum(shown_all[sid]["businesses"] for sid in touched),
            )
        )

    city_data = od.open_data()
    parks = od.nearest("car_parks", tuple(works["anchor"]), 3, city_data)
    near = nearby_closures(tuple(works["anchor"]), city_data)
    return RoadworksOut(
        today=today,
        lang=lang,
        sample=True,
        source=_pick(data, "source", lang),
        k_min=k_min,
        works=items,
        selected=works_id,
        shift_min=lo,
        shift_max=hi,
        planned=planned,
        moved=moved,
        best=best,
        streets=streets,
        groups_hidden=hidden,
        insight=insight(_pick(works, "name", lang), planned, moved, best, lang),
        car_parks=[
            CarPark(name=_pick(p, "name", lang), distance_m=p["distance_m"], url=p.get("url"))
            for p in parks
        ],
        car_parks_source={
            k: v for k, v in od.source("car_parks", city_data).items() if isinstance(v, str | bool)
        },
        closures=near,
        closures_total=len(city_data["datasets"].get("road_closures", {}).get("items", [])),
        closures_source=closures_source(city_data),
        shop_offer=shop_offer,
        requests=[r for r in (requests or []) if r.works_id == works_id],
    )


def nearby_closures(at: tuple[float, float], data: dict, within_m: int = 1500, n: int = 3):
    """Real Waze road closures closest to a point, one per street."""
    seen: set[str] = set()
    out = []
    for c in od.nearest("road_closures", at, 50, data):
        street = c.get("street") or "?"
        if c["distance_m"] > within_m or street in seen:
            continue
        seen.add(street)
        out.append(Closure(street=street, distance_m=c["distance_m"], reported=c.get("reported")))
        if len(out) == n:
            break
    return out


def closures_source(data: dict) -> dict[str, str | bool]:
    ds = data["datasets"].get("road_closures", {})
    return {
        "title": ds.get("title", ""),
        "url": ds.get("dataset_url", ""),
        "licence": ds.get("licence", "CC BY 4.0"),
        "fetched": ds.get("fetched", data.get("fetched", "")),
        "live": bool(data.get("live")),
    }


def _span(start: date, end: date, lang: str) -> str:
    from app.routers.city import _span as span

    return span(start, end, lang)  # type: ignore[arg-type]


def insight(name: str, planned: Scenario, moved: Scenario, best: Scenario, lang: str) -> str:
    from app.agents.text import eur

    el = lang == "el"
    if moved.shift_weeks == 0:
        if best.shift_weeks == 0 or (best.below_buffer, best.bridge_cents) >= (
            planned.below_buffer,
            planned.bridge_cents,
        ):
            return (
                f"{name}: οι προγραμματισμένες ημερομηνίες είναι ήδη οι λιγότερο επιβαρυντικές."
                if el
                else f"{name}: the planned dates are already the least harmful."
            )
        if best.below_buffer == planned.below_buffer:
            return (
                f"Αν μεταφερθούν στις {_span(best.start, best.end, lang)}, οι επιχειρήσεις κάτω από το "
                f"ταμειακό απόθεμα μένουν {best.below_buffer}, αλλά η χρηματοδότηση-γέφυρα πέφτει στις "
                f"{eur(best.bridge_cents, lang)} από {eur(planned.bridge_cents, lang)}."
                if el
                else f"Moved to {_span(best.start, best.end, lang)}, the same {best.below_buffer} "
                f"businesses drop below their cash buffer, but the bridge financing needed falls to "
                f"{eur(best.bridge_cents, lang)} from {eur(planned.bridge_cents, lang)}."
            )
        return (
            f"Αν μεταφερθούν στις {_span(best.start, best.end, lang)}, κάτω από το ταμειακό απόθεμα "
            f"πέφτουν {best.below_buffer} επιχειρήσεις αντί για {planned.below_buffer}, και η "
            f"χρηματοδότηση-γέφυρα που χρειάζεται γίνεται {eur(best.bridge_cents, lang)} αντί για "
            f"{eur(planned.bridge_cents, lang)}."
            if el
            else f"Moved to {_span(best.start, best.end, lang)}, {best.below_buffer} businesses "
            f"would drop below their cash buffer instead of {planned.below_buffer}, and the bridge "
            f"financing needed falls to {eur(best.bridge_cents, lang)} from "
            f"{eur(planned.bridge_cents, lang)}."
        )
    better = moved.below_buffer < planned.below_buffer
    worse = moved.below_buffer > planned.below_buffer
    if el:
        verdict = "καλύτερα" if better else "χειρότερα" if worse else "το ίδιο"
        return (
            f"Στις {_span(moved.start, moved.end, lang)}: {moved.below_buffer} επιχειρήσεις κάτω από "
            f"το απόθεμα (αντί για {planned.below_buffer}), πωλήσεις σε κίνδυνο "
            f"{eur(moved.sales_at_risk_cents, lang)} (αντί για {eur(planned.sales_at_risk_cents, lang)}), "
            f"γέφυρα {eur(moved.bridge_cents, lang)}. Συνολικά: {verdict}."
        )
    verdict = "better" if better else "worse" if worse else "about the same"
    return (
        f"On {_span(moved.start, moved.end, lang)}: {moved.below_buffer} businesses below their "
        f"buffer (instead of {planned.below_buffer}), {eur(moved.sales_at_risk_cents, lang)} of "
        f"sales at risk (instead of {eur(planned.sales_at_risk_cents, lang)}), "
        f"{eur(moved.bridge_cents, lang)} of bridge financing. Overall: {verdict}."
    )
