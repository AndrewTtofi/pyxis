# ruff: noqa: E501  (bilingual prose templates)
"""Smart Nicosia inside the places people already look (contract: docs/smart-nicosia.md).

- `prep(...)`: for the business. The city events already in the forecast (app.signals.smart_nicosia)
  turned into one line for Home, a band on the cash-flow chart, and stock and staffing tips
  ("Christmas market: order about 20% more flour and butter, add one Saturday shift"). Read only:
  it never changes the forecast.
- `resident(...)`: for a resident (the personal account). Municipal fees due, parking spending and a
  cheaper municipal car park, road closures and works on the usual drive, events this weekend,
  the bus/bike saving and local Nicosia shops on Jinius. The fee payment and the local order run
  only after a tap and are audited (routers/city.py).

Sample settings, tariffs, route and shops: api/data/nicosia_city_life.json. Real data referenced:
the Municipality's events feed and the Waze closures in nicosia_open_data.json.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.text import MONTHS_EL, MONTHS_EN, eur
from app.data import load_data
from app.forecast.engine import HORIZON_DAYS
from app.models import AuditLog
from app.signals import city_extras, city_fees
from app.signals import nicosia_open_data as od
from app.signals.smart_nicosia import Signal

ORDER_ACTION = "city.local.order"
TipKind = Literal["stock", "staff", "delivery"]
CardKind = Literal["fees", "parking", "route", "events", "transport", "local"]
Partner = Literal["boc", "jinius", "nicosia", "pyxis"]


def config() -> dict:
    return load_data("nicosia_city_life.json")


def _pick(row: dict, key: str, lang: str) -> str:
    return row.get(f"{key}_el", row[key]) if lang == "el" else row[key]


def _day(d: date, lang: str) -> str:
    months = MONTHS_EL if lang == "el" else MONTHS_EN
    return f"{d.day} {months[d.month - 1]}"


def _span(start: date, end: date, lang: str) -> str:
    months = MONTHS_EL if lang == "el" else MONTHS_EN
    if start == end:
        return _day(start, lang)
    if start.month == end.month:
        return f"{start.day}–{end.day} {months[end.month - 1]}"
    return f"{start.day} {months[start.month - 1]} – {end.day} {months[end.month - 1]}"


# ---- Business: city events as stock and staffing tips ---------------------------------------
class CityMark(BaseModel):
    id: str
    kind: str  # market | festival | sales | roadworks
    name: str
    start: date
    end: date
    uplift: float  # the forecast's own value, e.g. 0.18
    direction: Literal["up", "down"]


class PrepTip(BaseModel):
    id: str
    event_id: str
    kind: TipKind
    text: str
    href: str


class PrepOut(BaseModel):
    today: date
    lang: str
    sample: bool
    source_label: str
    signal_enabled: bool
    headline: str | None  # one line for Home: the next (or current) city event and what to do
    headline_event_id: str | None
    marks: list[CityMark]  # for the cash-flow chart
    tips: list[PrepTip]  # stock + staffing, soonest first


def stock_pct(uplift: float, step: int = 5) -> int:
    """The uplift as a whole stock change, rounded to the nearest `step`% (at least `step`)."""
    return max(step, round(abs(uplift) * 100 / step) * step)


def prep(today: date, signals: list[Signal], sector: str, lang: str) -> PrepOut:
    cfg = config()
    p = cfg["prep"]
    sec = p["sectors"].get(sector, p["sectors"]["default"])
    meta = load_data("nicosia_city.json")["event_meta"]
    el = lang == "el"
    items, peak = _pick(sec, "items", lang), _pick(sec, "peak_day", lang)

    marks: list[CityMark] = []
    tips: list[PrepTip] = []
    lines: dict[str, str] = {}
    for s in sorted(signals, key=lambda s: (s.start, s.id)):
        if s.end < today or s.uplift == 0:
            continue
        up = s.uplift > 0
        name = s.name_el if el else s.name
        marks.append(
            CityMark(
                id=s.id,
                kind=meta.get(s.id, {}).get("kind", "festival"),
                name=name,
                start=s.start,
                end=s.end,
                uplift=s.uplift,
                direction="up" if up else "down",
            )
        )
        pct = stock_pct(s.uplift, p["round_to_pct"])
        span = _span(s.start, s.end, lang)
        stock = (
            (
                f"{name} ({span}): παραγγείλτε περίπου {pct}% περισσότερο {items}."
                if up
                else f"{name} ({span}): παραγγείλτε περίπου {pct}% λιγότερο {items}."
            )
            if el
            else (
                f"{name} ({span}): order about {pct}% more {items}."
                if up
                else f"{name} ({span}): order about {pct}% less {items}."
            )
        )
        tips.append(
            PrepTip(
                id=f"{s.id}:stock", event_id=s.id, kind="stock", text=stock, href="/inventory#stock"
            )
        )
        todo = [
            (
                f"παραγγείλτε {pct}% περισσότερο {items}"
                if up
                else f"παραγγείλτε {pct}% λιγότερο {items}"
            )
            if el
            else (f"order {pct}% more {items}" if up else f"order {pct}% less {items}")
        ]
        if up and s.uplift >= p["min_uplift_for_shift"]:
            short = (s.end - s.start).days + 1 <= p["short_event_days"]
            when = span if short else (f"τα {peak}" if el else f"on {peak}s")
            shift = (
                f"{name}: βάλτε μία βάρδια ακόμα {when}."
                if el
                else f"{name}: add one shift {when}."
            )
            tips.append(
                PrepTip(id=f"{s.id}:staff", event_id=s.id, kind="staff", text=shift, href="/staff")
            )
            todo.append(f"μία βάρδια ακόμα {when}" if el else f"add one shift {when}")
        note = p["delivery_notes"].get(s.id)
        if note:
            tips.append(
                PrepTip(
                    id=f"{s.id}:delivery",
                    event_id=s.id,
                    kind="delivery",
                    text=_pick(note, "text", lang),
                    href="/offers",
                )
            )
        pct_people = round(abs(s.uplift) * 100)
        if el:
            mood = f"περίπου {pct_people}% {'περισσότεροι' if up else 'λιγότεροι'} πελάτες"
            lines[s.id] = f"Λευκωσία: {name}, {span}. Αναμένονται {mood}: {', '.join(todo)}."
        else:
            mood = f"about {pct_people}% {'more' if up else 'fewer'} customers"
            lines[s.id] = f"Nicosia: {name}, {span}. Expect {mood}: {', '.join(todo)}."

    first = marks[0] if marks else None
    return PrepOut(
        today=today,
        lang=lang,
        sample=True,
        source_label=_pick(cfg, "source_label", lang),
        signal_enabled=bool(signals),
        headline=lines[first.id] if first else None,
        headline_event_id=first.id if first else None,
        marks=marks,
        tips=tips,
    )


# ---- Resident: the city for the personal account --------------------------------------------
class ResidentCard(BaseModel):
    id: str
    kind: CardKind
    partner: Partner
    title: str
    body: str
    amount_cents: int | None  # the money in it (fee, monthly saving, basket)
    href: str
    cta: str
    action: Literal["pay_fee", "order_local"] | None  # runs only after the user's tap
    target_id: str | None


class WeekendEvent(BaseModel):
    id: str
    name: str
    place: str
    day: date
    time: str
    price_cents: int
    free: bool
    url: str


class LocalShop(BaseModel):
    id: str
    name: str
    street: str
    what: str
    basket_cents: int
    pickup: str
    ordered: bool
    reference: str | None


class Works(BaseModel):
    id: str
    name: str
    place: str
    start: date
    end: date


class ParkingOut(BaseModel):
    month_cents: int  # what the household paid for street parking, a month (last 3 months)
    trips_month: int
    car_park: str
    walk_minutes: int
    street_cents_per_hour: int
    car_park_cents_per_hour: int
    saving_month_cents: int


class ResidentOut(BaseModel):
    today: date
    lang: str
    sample: bool
    source_label: str
    home_label: str
    route_name: str
    headline: str
    cards: list[ResidentCard]
    weekend_start: date
    weekend_end: date
    weekend: list[WeekendEvent]
    closures: list[str]  # real Waze closures near the usual drive (street names)
    works: list[Works]  # planned works near the usual drive, inside 90 days
    parking: ParkingOut
    shops: list[LocalShop]
    fees_total_cents: int
    fees_next_due: date | None


def weekend(today: date) -> tuple[date, date]:
    """This weekend: Saturday and Sunday on or after today (today if it's Sunday)."""
    if today.weekday() == 6:
        return today - timedelta(days=1), today
    sat = today + timedelta(days=(5 - today.weekday()) % 7)
    return sat, sat + timedelta(days=1)


def _event_key(url: str) -> str:
    m = re.search(r"/(\d{4,6})(?:-\(\d+\))?/\?", url)
    return m.group(1) if m else url


def weekend_events(
    today: date, lang: str, data: dict | None = None
) -> tuple[date, date, list[WeekendEvent]]:
    cfg = config()["resident"]
    data = data or od.open_data()
    sat, sun = weekend(today)
    names = {k: v for k, v in cfg["weekend_events"].items() if not k.startswith("_")}
    out: list[WeekendEvent] = []
    seen: set[str] = set()
    for e in data["datasets"]["events"]["items"]:
        start, end = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
        if end < sat or start > sun:
            continue
        key = _event_key(e["url"])
        if key in seen:
            continue
        seen.add(key)
        meta = names.get(key, {})
        venue = e.get("venue_el", "")
        price = int(meta.get("price_cents", 0))
        out.append(
            WeekendEvent(
                id=key,
                name=e["name_el"].replace("\xa0", " ")
                if lang == "el" or not meta.get("name")
                else meta["name"],
                place=venue if lang == "el" else cfg["venues"].get(venue, venue),
                day=max(start, sat),
                time=e.get("time", ""),
                price_cents=price,
                free=price == 0,
                url=e["url"],
            )
        )
    out.sort(key=lambda w: (w.price_cents > 0, w.day, w.time, w.id))
    return sat, sun, out


def parking(transactions: list, today: date, lang: str) -> ParkingOut:
    cfg = config()["resident"]["parking"]
    start = today - timedelta(days=90)
    match = tuple(cfg["merchant_match"])
    tx = [
        t
        for t in transactions
        if t.category == "transport"
        and start <= t.date < today
        and t.amount_cents < 0
        and any(m in t.merchant.lower() for m in match)
    ]
    month = round(-sum(t.amount_cents for t in tx) / 3)
    ratio = cfg["car_park_cents_per_hour"] / cfg["street_cents_per_hour"]
    # Whole 50 cents: an estimate on sample tariffs.
    saving = round(month * (1 - ratio) / 50) * 50
    return ParkingOut(
        month_cents=month,
        trips_month=round(len(tx) / 3),
        car_park=_pick(cfg, "car_park", lang),
        walk_minutes=cfg["walk_minutes"],
        street_cents_per_hour=cfg["street_cents_per_hour"],
        car_park_cents_per_hour=cfg["car_park_cents_per_hour"],
        saving_month_cents=saving,
    )


def route(today: date, lang: str, data: dict | None = None) -> tuple[list[str], list[Works]]:
    cfg = config()["resident"]["route"]
    data = data or od.open_data()
    points = [tuple(w) for w in cfg["waypoints"]]
    radius = cfg["radius_m"]

    def near(at: tuple[float, float], r: int = radius) -> bool:
        return min(od.distance_m(p, at) for p in points) <= r

    streets: list[str] = []
    for c in data["datasets"]["road_closures"]["items"]:
        if c.get("lat") is None or not near((c["lat"], c["lon"])):
            continue
        street = re.sub(r"^E\d+\s*-\s*", "", c.get("street") or "").strip()
        if street and street not in streets:
            streets.append(street)
    end = today + timedelta(days=HORIZON_DAYS - 1)
    works = [
        Works(
            id=w["id"],
            name=_pick(w, "name", lang),
            place=_pick(w, "place", lang),
            start=date.fromisoformat(w["start"]),
            end=date.fromisoformat(w["end"]),
        )
        for w in load_data("nicosia_planned_works.json")["works"]
        if near(tuple(w["anchor"]), 600)
        and date.fromisoformat(w["end"]) >= today
        and date.fromisoformat(w["start"]) <= end
    ]
    works.sort(key=lambda w: (w.start, w.id))
    return streets, works


def orders(db: Session) -> dict[str, str]:
    """Local orders already sent (shop id → Jinius reference), from the audit log."""
    rows = db.scalars(
        select(AuditLog).where(AuditLog.action == ORDER_ACTION).order_by(AuditLog.id)
    ).all()
    return {r.entity_id: (r.details or {}).get("reference", "") for r in rows if r.entity_id}


def find_shop(shop_id: str) -> dict | None:
    return next((s for s in config()["resident"]["local_shops"] if s["id"] == shop_id), None)


def shops(lang: str, sent: dict[str, str]) -> list[LocalShop]:
    return [
        LocalShop(
            id=s["id"],
            name=_pick(s, "name", lang),
            street=_pick(s, "street", lang),
            what=_pick(s, "what", lang),
            basket_cents=s["basket_cents"],
            pickup=_pick(s, "pickup", lang),
            ordered=s["id"] in sent,
            reference=sent.get(s["id"]),
        )
        for s in config()["resident"]["local_shops"]
    ]


def resident(db: Session, transactions: list, today: date, lang: str) -> ResidentOut:
    cfg = config()
    res = cfg["resident"]
    el = lang == "el"
    data = od.open_data()
    money = lambda c: eur(c, lang)  # noqa: E731
    cards: list[ResidentCard] = []

    # Municipal fees (household)
    fees = city_fees.build(today, "household", lang, city_fees.payments(db))
    due = next((i for i in fees.items if i.status == "due"), None)
    if due:
        cards.append(
            ResidentCard(
                id="fees",
                kind="fees",
                partner="boc",
                title=(
                    f"{due.name}: {money(due.amount_cents)} έως {_day(due.due, lang)} {due.due.year}"
                    if el
                    else f"{due.name}: {money(due.amount_cents)} due {_day(due.due, lang)} {due.due.year}"
                ),
                body=(
                    "Προγραμματίστε το με την Τράπεζα Κύπρου για την ημέρα λήξης και ξεχάστε το. Το ποσό είναι εκτίμηση."
                    if el
                    else "Schedule it with Bank of Cyprus for the due date and forget about it. The amount is an estimate."
                ),
                amount_cents=due.amount_cents,
                href="/personal/city#fees",
                cta="Προγραμματισμός πληρωμής" if el else "Schedule payment",
                action="pay_fee",
                target_id=due.id,
            )
        )
    elif fees.items:
        nxt = fees.items[0]
        cards.append(
            ResidentCard(
                id="fees",
                kind="fees",
                partner="boc",
                title=(
                    f"{nxt.name}: προγραμματίστηκε για {_day(nxt.due, lang)} {nxt.due.year}"
                    if el
                    else f"{nxt.name}: scheduled for {_day(nxt.due, lang)} {nxt.due.year}"
                ),
                body="Η Τράπεζα Κύπρου θα πληρώσει τον Δήμο την ημέρα λήξης."
                if el
                else "Bank of Cyprus pays the Municipality on the due date.",
                amount_cents=nxt.amount_cents,
                href="/personal/city#fees",
                cta="Λεπτομέρειες" if el else "Details",
                action=None,
                target_id=None,
            )
        )

    # Parking
    park = parking(transactions, today, lang)
    if park.month_cents > 0 and park.saving_month_cents > 0:
        cards.append(
            ResidentCard(
                id="parking",
                kind="parking",
                partner="nicosia",
                title=(
                    f"Παρκάρετε στον {res['parking']['car_park_acc_el']} και γλιτώστε περίπου {money(park.saving_month_cents)} τον μήνα"
                    if el
                    else f"Park at {park.car_park} and save about {money(park.saving_month_cents)} a month"
                ),
                body=(
                    f"Πληρώνετε περίπου {money(park.month_cents)} τον μήνα για στάθμευση στον δρόμο. Ο δημοτικός χώρος είναι {park.walk_minutes} λεπτά με τα πόδια από την παλιά πόλη, στη μισή τιμή (δείγμα τιμών)."
                    if el
                    else f"You pay about {money(park.month_cents)} a month for street parking. The Municipality's car park is {park.walk_minutes} minutes' walk from the old town, at half the price (sample tariffs)."
                ),
                amount_cents=park.saving_month_cents,
                href="/personal/city#route",
                cta="Δείτε τη διαδρομή" if el else "See your route",
                action=None,
                target_id=None,
            )
        )

    # Usual drive: real closures + planned works
    closures, works = route(today, lang, data)
    if closures or works:
        parts = []
        if closures:
            parts.append(
                f"κλειστοί δρόμοι σε {len(closures)} σημεία ({', '.join(closures[:2])})"
                if el
                else f"closures on {len(closures)} streets ({', '.join(closures[:2])})"
            )
        if works:
            w = works[0]
            parts.append(f"{w.name}, {_span(w.start, w.end, lang)}")
        cards.append(
            ResidentCard(
                id="route",
                kind="route",
                partner="nicosia",
                title=("Στη συνηθισμένη σας διαδρομή: " if el else "On your usual drive: ")
                + "; ".join(parts),
                body=(
                    "Ξεκινήστε 10 λεπτά νωρίτερα ή αφήστε το αυτοκίνητο στον Προμαχώνα Τρίπολης."
                    if el
                    else "Leave 10 minutes earlier, or leave the car at Tripoli Bastion."
                ),
                amount_cents=None,
                href="/personal/city#route",
                cta="Δείτε τη διαδρομή" if el else "See your route",
                action=None,
                target_id=None,
            )
        )

    # Events this weekend
    sat, sun, events = weekend_events(today, lang, data)
    if events:
        free = [e for e in events if e.free]
        top = (free or events)[0]
        cards.append(
            ResidentCard(
                id="events",
                kind="events",
                partner="nicosia",
                title=(
                    f"Αυτό το Σαββατοκύριακο: {len(events)} εκδηλώσεις στη Λευκωσία, οι {len(free)} δωρεάν"
                    if el
                    else f"This weekend: {len(events)} events in Nicosia, {len(free)} of them free"
                ),
                body=(
                    f"Για παράδειγμα: {top.name}, {top.place}."
                    if el
                    else f"For example: {top.name}, {top.place}."
                ),
                amount_cents=None,
                href="/personal/city#weekend",
                cta="Δείτε τις εκδηλώσεις" if el else "See the events",
                action=None,
                target_id=None,
            )
        )

    # Bus and bike vs fuel
    mob = city_extras.mobility(transactions, today, lang)
    if mob.net_month_cents > 0:
        cards.append(
            ResidentCard(
                id="transport",
                kind="transport",
                partner="pyxis",
                title=mob.headline,
                body=(
                    f"Από τα δικά σας έξοδα για καύσιμα και στάθμευση ({money(mob.fuel_month_cents + mob.parking_month_cents)} τον μήνα), μείον τα εισιτήρια."
                    if el
                    else f"From your own fuel and parking spending ({money(mob.fuel_month_cents + mob.parking_month_cents)} a month), minus the fares."
                ),
                amount_cents=mob.net_month_cents,
                href="/personal/save",
                cta="Δείτε πώς" if el else "See how",
                action=None,
                target_id=None,
            )
        )

    # Local shops on Jinius
    local = shops(lang, orders(db))
    nxt_shop = next((s for s in local if not s.ordered), None)
    if nxt_shop:
        cards.append(
            ResidentCard(
                id="local",
                kind="local",
                partner="jinius",
                title=(
                    f"Αγοράστε από το {nxt_shop.name} μέσω Jinius"
                    if el
                    else f"Buy from {nxt_shop.name} on Jinius"
                ),
                body=(
                    f"{nxt_shop.what}, περίπου {money(nxt_shop.basket_cents)}, παραλαβή {nxt_shop.pickup}. Τα χρήματα μένουν στη Λευκωσία."
                    if el
                    else f"{nxt_shop.what}, about {money(nxt_shop.basket_cents)}, pick up {nxt_shop.pickup}. The money stays in Nicosia."
                ),
                amount_cents=nxt_shop.basket_cents,
                href="/personal/city#local",
                cta="Παραγγελία" if el else "Order",
                action="order_local",
                target_id=nxt_shop.id,
            )
        )

    saving = park.saving_month_cents + max(mob.net_month_cents, 0)
    headline = (
        (
            f"Η πόλη μπορεί να σας γλιτώσει περίπου {money(saving)} τον μήνα."
            if saving > 0
            else "Τι γίνεται στην πόλη σας αυτή την εβδομάδα."
        )
        if el
        else (
            f"Your city could save you about {money(saving)} a month."
            if saving > 0
            else "What's on in your city this week."
        )
    )
    return ResidentOut(
        today=today,
        lang=lang,
        sample=True,
        source_label=_pick(cfg, "source_label", lang),
        home_label=_pick(res, "home_label", lang),
        route_name=_pick(res["route"], "name", lang),
        headline=headline,
        cards=cards,
        weekend_start=sat,
        weekend_end=sun,
        weekend=events,
        closures=closures,
        works=works,
        parking=park,
        shops=local,
        fees_total_cents=fees.total_cents,
        fees_next_due=fees.next_due,
    )
