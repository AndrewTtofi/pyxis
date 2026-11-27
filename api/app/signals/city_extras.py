# ruff: noqa: E501  (bilingual prose templates)
"""More city data that moves money (all read only, none of it changes the base forecast):

- Weather risk (N6): the Met Department's real 5-day Lefkosia forecast; rain lowers expected
  takings on that day (sample sensitivity, stronger on market days). Shown as a separate note,
  never inside the 90-day forecast, so the demo numbers stay as they are.
- Parking pricing (N5, the published sub-theme "Automated parking pricing based on traffic
  data"): a recommended hourly price per real municipal car park and week, from the street's
  footfall index (city events, roadworks), real events nearby and real Waze road closures.
- Bus and bike nudge (N7): what taking the bus two days a week would save the household, from
  its own fuel and parking spending, with the real nearest bus stops and bike-share stations.
"""

from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel

from app.agents.text import eur
from app.data import load_data
from app.signals import nicosia_open_data as od
from app.signals.smart_nicosia import Signal


def config() -> dict:
    return load_data("nicosia_parking_pricing.json")


def _src(data: dict, key: str) -> dict[str, str | bool]:
    ds = data["datasets"].get(key, {})
    return {
        "title": ds.get("title", ""),
        "url": ds.get("dataset_url", ""),
        "licence": ds.get("licence", data.get("licence", "CC BY 4.0")),
        "fetched": ds.get("fetched", data.get("fetched", "")),
        "live": bool(data.get("live")),
    }


# ---- N6: weather risk --------------------------------------------------------------------
class WeatherDay(BaseModel):
    date: date
    rain_mm: float
    temp_max_c: float
    market_day: bool  # Friday/Saturday or a city-event day on the shop's street
    impact_pct: int  # change in that day's takings (negative = fewer)
    takings_cents: int  # expected takings that day (from the forecast)
    effect_cents: int


class WeatherOut(BaseModel):
    today: date
    days: list[WeatherDay]
    total_effect_cents: int
    in_forecast: bool  # always False: a separate what-if, not inside the base forecast
    summary: str
    source: dict[str, str | bool]


def weather_days(rows: list[dict], today: date) -> dict[date, tuple[float, float]]:
    out: dict[date, tuple[float, float]] = {}
    for r in rows:
        d = date.fromisoformat(r["time"][:10])
        if d < today:
            continue
        rain, tmax = out.get(d, (0.0, -99.0))
        out[d] = (round(rain + r["rain_mm"], 1), max(tmax, r["temp_c"]))
    return out


def weather_risk(
    today: date,
    takings: dict[date, int],
    event_days: set[date],
    lang: str,
) -> WeatherOut:
    """`takings`: expected takings per day from the forecast (by the day the sale is made)."""
    data = od.open_data()
    cfg = config()["weather"]
    days = []
    for d, (rain, tmax) in sorted(
        weather_days(data["datasets"]["weather_forecast"]["items"], today).items()
    ):
        market = d.weekday() in (4, 5) or d in event_days
        pct = 0.0
        if rain >= cfg["heavy_mm"]:
            pct = cfg["heavy_pct"]
        elif rain >= cfg["light_mm"]:
            pct = cfg["light_pct"]
        if market:
            pct *= cfg["market_day_factor"]
        base = takings.get(d, 0)
        days.append(
            WeatherDay(
                date=d,
                rain_mm=rain,
                temp_max_c=tmax,
                market_day=market,
                impact_pct=round(pct),
                takings_cents=base,
                effect_cents=round(base * pct / 10_000) * 100,  # whole euros
            )
        )
    total = sum(x.effect_cents for x in days)
    wet = [x for x in days if x.effect_cents < 0]
    from app.agents.text import day as day_text

    if wet:
        worst = min(wet, key=lambda x: x.effect_cents)
        summary = (
            f"Βροχή {worst.rain_mm:g} mm στις {day_text(worst.date, 'el')}: περίπου {eur(-worst.effect_cents, 'el')} λιγότερες εισπράξεις εκείνη τη μέρα. "
            f"Η βασική πρόβλεψη δεν περιλαμβάνει τον καιρό."
            if lang == "el"
            else f"Rain ({worst.rain_mm:g} mm) on {day_text(worst.date, 'en')}: about {eur(-worst.effect_cents)} less in takings that day. "
            f"The base forecast doesn't include the weather."
        )
    else:
        summary = (
            "Δεν προβλέπεται βροχή που να επηρεάζει τις πωλήσεις τις επόμενες μέρες."
            if lang == "el"
            else "No rain expected that would affect your sales in the next few days."
        )
    return WeatherOut(
        today=today,
        days=days,
        total_effect_cents=total,
        in_forecast=False,
        summary=summary,
        source=_src(data, "weather_forecast"),
    )


# ---- N5: parking pricing -----------------------------------------------------------------
class ParkingWeek(BaseModel):
    start: date
    demand_index: int
    price_cents: int
    change_cents: int  # against the base tariff
    reasons: list[str]


class ParkingArea(BaseModel):
    car_park: str
    url: str | None
    street: str
    distance_m: int
    closures_nearby: int
    weeks: list[ParkingWeek]


class ParkingOut(BaseModel):
    today: date
    base_cents: int
    areas: list[ParkingArea]
    summary: str
    sources: dict[str, dict[str, str | bool]]


def price_for(index: int, cfg: dict) -> int:
    steps = round((index - 100) / cfg["index_per_step"])
    return max(
        cfg["min_cents"],
        min(cfg["max_cents"], cfg["base_cents_per_hour"] + steps * cfg["step_cents"]),
    )


def parking_pricing(today: date, signals: list[Signal], lang: str) -> ParkingOut:
    from app.routers.city import _pick, week_footfall

    cfg = config()
    data = od.open_data()
    city = load_data("nicosia_city.json")
    names = {s["id"]: s for s in city["cohort"]["streets"]}
    k_min = int(city["cohort"]["k_min"])
    shown = {st["id"] for st in city["cohort"]["streets"] if st["businesses"] >= k_min}
    # Only streets the Municipality view shows (k-anonymity), so no hidden group is named.
    anchors = {k: tuple(v) for k, v in cfg["street_anchors"].items() if k in shown}
    events = data["datasets"].get("events", {}).get("items", [])
    closures = data["datasets"].get("road_closures", {}).get("items", [])
    weeks = [
        (today + timedelta(weeks=w), today + timedelta(weeks=w, days=6))
        for w in range(cfg["weeks"])
    ]
    el = lang == "el"

    areas = []
    for park in data["datasets"]["car_parks"]["items"]:
        at = (park["lat"], park["lon"])
        street, dist = min(
            ((sid, od.distance_m(at, a)) for sid, a in anchors.items()), key=lambda x: x[1]
        )
        if dist > cfg["car_park_radius_m"]:
            continue
        indexes = []
        for sig in signals:
            idx = city["event_meta"].get(sig.id, {}).get("streets", {}).get(street)
            if idx:
                indexes.append((sig.start, sig.end, idx))
        near_closures = sum(
            1
            for c in closures
            if od.distance_m(at, (c["lat"], c["lon"])) <= cfg["closure_radius_m"]
        )
        rows = []
        for ws, we in weeks:
            idx = week_footfall(ws, we, indexes)
            reasons = []
            if idx >= 105:
                reasons.append(
                    "busier street (city events)" if not el else "περισσότερη κίνηση (εκδηλώσεις)"
                )
            elif idx <= 95:
                reasons.append(
                    "quieter street (roadworks or low season)"
                    if not el
                    else "λιγότερη κίνηση (έργα ή χαμηλή περίοδος)"
                )
            n_ev = 0
            for e in events:
                pt = cfg["venue_points"].get(e["venue_el"])
                s, en = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
                if (
                    pt
                    and s <= we
                    and en >= ws
                    and od.distance_m(at, tuple(pt)) <= cfg["event_radius_m"]
                ):
                    n_ev += 1
            if n_ev:
                idx += n_ev * cfg["event_points"]
                reasons.append(
                    f"{n_ev} real events nearby"
                    if not el
                    else f"{n_ev} πραγματικές εκδηλώσεις κοντά"
                )
            if near_closures and ws == today:
                idx += min(cfg["closure_cap"], near_closures * cfg["closure_points"])
                reasons.append(
                    f"{near_closures} road closures nearby today (Waze)"
                    if not el
                    else f"{near_closures} κλειστοί δρόμοι κοντά σήμερα (Waze)"
                )
            price = price_for(idx, cfg)
            rows.append(
                ParkingWeek(
                    start=ws,
                    demand_index=idx,
                    price_cents=price,
                    change_cents=price - cfg["base_cents_per_hour"],
                    reasons=reasons,
                )
            )
        areas.append(
            ParkingArea(
                car_park=_pick(park, "name", lang),
                url=park.get("url"),
                street=_pick(names[street], "name", lang) if street in names else street,
                distance_m=dist,
                closures_nearby=near_closures,
                weeks=rows,
            )
        )
    areas.sort(key=lambda a: (-max(w.price_cents for w in a.weeks), a.car_park))
    up = sum(1 for a in areas for w in a.weeks if w.change_cents > 0)
    down = sum(1 for a in areas for w in a.weeks if w.change_cents < 0)
    summary = (
        f"{len(areas)} δημοτικοί χώροι στάθμευσης στην παλιά πόλη, {cfg['weeks']} εβδομάδες: {up} φορές υψηλότερη τιμή όταν ο δρόμος γεμίζει, "
        f"{down} φορές χαμηλότερη για να επιστρέψουν οι πελάτες όταν αδειάζει."
        if el
        else f"{len(areas)} municipal car parks in the old town, {cfg['weeks']} weeks: a higher price {up} times when the street fills up, "
        f"a lower one {down} times to bring shoppers back when it empties."
    )
    return ParkingOut(
        today=today,
        base_cents=cfg["base_cents_per_hour"],
        areas=areas,
        summary=summary,
        sources={
            "car_parks": _src(data, "car_parks"),
            "events": _src(data, "events"),
            "road_closures": _src(data, "road_closures"),
        },
    )


# ---- N7: bus and bike nudge --------------------------------------------------------------
class Place(BaseModel):
    name: str
    distance_m: int
    bikes: int | None = None


class MobilityOut(BaseModel):
    today: date
    fuel_month_cents: int
    parking_month_cents: int
    bus_days_per_week: int
    fare_cents: int
    saved_month_cents: int  # fuel and parking not spent
    fares_month_cents: int
    net_month_cents: int
    home_label: str
    stop_home: Place | None
    stop_work: Place | None
    bike_work: Place | None
    headline: str
    sources: dict[str, dict[str, str | bool]]


SHOP_POINT = (35.170634, 33.361241)


def mobility(transactions: list, today: date, lang: str) -> MobilityOut:
    """`transactions`: the household's (app.personal.scenario.Tx), oldest first."""
    cfg = config()["mobility"]
    data = od.open_data()
    start = today - timedelta(days=90)
    tx = [
        t
        for t in transactions
        if t.category == "transport" and start <= t.date < today and t.amount_cents < 0
    ]
    parking = -sum(
        t.amount_cents
        for t in tx
        if "parking" in t.merchant.lower() or "στάθμευσ" in t.merchant.lower()
    )
    fuel = -sum(t.amount_cents for t in tx) - parking
    months = 3
    fuel_m, park_m = round(fuel / months), round(parking / months)
    share = cfg["bus_days_per_week"] / cfg["car_days_per_week"]
    # Whole euros: these are estimates.
    saved = round((fuel_m + park_m) * share / 100) * 100
    fares = round(cfg["bus_days_per_week"] * 2 * cfg["fare_cents"] * 52 / 12 / 100) * 100
    net = saved - fares
    home = tuple(cfg["home"])

    def first(key: str, at: tuple[float, float], bikes: bool = False) -> Place | None:
        rows = od.nearest(key, at, 1, data)
        if not rows:
            return None
        r = rows[0]
        return Place(
            name=_name(r, lang), distance_m=r["distance_m"], bikes=r.get("bikes") if bikes else None
        )

    el = lang == "el"
    if net > 0:
        headline = (
            f"Με το λεωφορείο {cfg['bus_days_per_week']} μέρες την εβδομάδα γλιτώνετε περίπου {eur(net, 'el')} τον μήνα."
            if el
            else f"Taking the bus {cfg['bus_days_per_week']} days a week saves you about {eur(net)} a month."
        )
    else:
        headline = (
            "Με τα σημερινά σας έξοδα, το λεωφορείο δεν σας γλιτώνει χρήματα."
            if el
            else "At what you spend today, the bus wouldn't save you money."
        )
    return MobilityOut(
        today=today,
        fuel_month_cents=fuel_m,
        parking_month_cents=park_m,
        bus_days_per_week=cfg["bus_days_per_week"],
        fare_cents=cfg["fare_cents"],
        saved_month_cents=saved,
        fares_month_cents=fares,
        net_month_cents=net,
        home_label=cfg["home_label_el"] if el else cfg["home_label"],
        stop_home=first("bus_stops", home),
        stop_work=first("bus_stops", SHOP_POINT),
        bike_work=first("bike_stations", SHOP_POINT, bikes=True),
        headline=headline,
        sources={
            "bus_stops": _src(data, "bus_stops"),
            "bike_stations": _src(data, "bike_stations"),
        },
    )


def _name(row: dict, lang: str) -> str:
    if lang == "el" and row.get("name_el"):
        return row["name_el"]
    return row.get("name") or row.get("name_el") or ""
