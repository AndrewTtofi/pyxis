"""Smart Nicosia: the city signal made visible, for the shop and for the Municipality.

Contract: docs/smart-nicosia.md.

- GET /city/overview: the shop's street, footfall for the next 90 days against normal, the city
  events that move it, and what each one does to expected sales in euros. The euro effect is
  measured by running the real forecast with and without that event's uplift, so the numbers
  are exactly the ones the forecast uses (app.signals.smart_nicosia).
- GET /city/municipality: what Nicosia Municipality would see. An anonymised, aggregated view of
  Pyxis businesses by old-town street: which streets get squeezed in which weeks and how many
  businesses an event or roadworks touches. Groups smaller than k = 5 are never shown, and no
  figure includes them (so they can't be worked out by subtraction).

Both read sample data (api/data/nicosia_footfall.json + nicosia_city.json), clearly labelled.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.text import MONTHS_EL, MONTHS_EN, eur
from app.config import get_settings
from app.data import load_data
from app.db import get_db
from app.forecast import service
from app.forecast.engine import HORIZON_DAYS, Adjustments, Forecast
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.routers.bank import _bank_error, active_connection
from app.signals.smart_nicosia import Signal, daily_uplift

router = APIRouter(prefix="/city", tags=["city"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
Lang = Literal["en", "el"]
LangQ = Annotated[Lang, Query()]

SALES = ("card_sales", "cash_deposit")
WEEKS = -(-HORIZON_DAYS // 7)  # 13 seven-day buckets from today (the last one is shorter)
Partner = Literal["boc", "jinius", "pyxis"]
Level = Literal["ok", "watch", "squeezed"]


# ---- Models ---------------------------------------------------------------------------
class Shop(BaseModel):
    street: str
    area: str
    sector: str


class Week(BaseModel):
    start: date
    end: date
    footfall_index: int  # 100 = a normal week
    expected_sales_cents: int  # card + cash takings in the forecast, with the city signal
    normal_sales_cents: int  # the same forecast without the city signal
    effect_cents: int


class CityEvent(BaseModel):
    id: str
    kind: str  # market | festival | sales | roadworks | parking
    name: str
    place: str
    start: date
    end: date
    source: str
    in_forecast: bool
    footfall_index: int | None  # None for notices with no measured footfall effect
    uplift: float | None  # change in expected sales, e.g. 0.18 for +18% (same as the forecast)
    effect_cents: int | None  # euro effect on expected sales inside the 90 days


class Suggestion(BaseModel):
    id: str
    partner: Partner
    title: str
    body: str
    href: str
    cta: str


class OverviewOut(BaseModel):
    today: date
    horizon_end: date
    lang: Lang
    sample: bool
    source_label: str
    source_note: str
    shop: Shop
    signal_enabled: bool
    weeks: list[Week]
    events: list[CityEvent]
    expected_sales_cents: int
    normal_sales_cents: int
    total_effect_cents: int
    suggestions: list[Suggestion]


class StreetWeek(BaseModel):
    start: date
    footfall_index: int
    tight_pct: int  # share of the street's businesses expected below their cash buffer, %
    tight_count: int
    level: Level


class Street(BaseModel):
    id: str
    name: str
    district: str
    businesses: int
    is_your_street: bool
    weeks: list[StreetWeek]
    worst_week: date
    worst_tight_pct: int
    squeezed_weeks: int


class EventReach(BaseModel):
    id: str
    kind: str
    name: str
    start: date
    end: date
    streets: int
    businesses: int
    street_ids: list[str]  # visible streets only
    direction: Literal["up", "down"]


class Insight(BaseModel):
    id: str
    text: str


class MunicipalityOut(BaseModel):
    today: date
    lang: Lang
    sample: bool
    source_label: str
    cohort_note: str
    k_min: int
    businesses: int  # visible groups only
    streets_shown: int
    groups_hidden: int
    week_starts: list[date]
    streets: list[Street]
    events: list[EventReach]
    insights: list[Insight]


# ---- Wording --------------------------------------------------------------------------
def _span(start: date, end: date, lang: Lang) -> str:
    months = MONTHS_EL if lang == "el" else MONTHS_EN
    if start.month == end.month:
        return f"{start.day}–{end.day} {months[end.month - 1]}"
    return f"{start.day} {months[start.month - 1]} – {end.day} {months[end.month - 1]}"


def _pct(value: float, lang: Lang) -> str:
    n = round(value * 100)
    return f"{'+' if n > 0 else '−' if n < 0 else ''}{abs(n)}%"


def _pick(row: dict, key: str, lang: Lang) -> str:
    return row.get(f"{key}_el", row[key]) if lang == "el" else row[key]


# ---- Pure helpers (unit-tested) -------------------------------------------------------
def sales_by_day(f: Forecast) -> dict[date, int]:
    out: dict[date, int] = {}
    for e in f.events:
        if e.category in SALES:
            out[e.date] = out.get(e.date, 0) + e.amount_cents
    return out


def week_buckets(today: date, days: int = HORIZON_DAYS) -> list[tuple[date, date]]:
    out = []
    for w in range(-(-days // 7)):
        s = today + timedelta(days=7 * w)
        out.append((s, min(s + timedelta(days=6), today + timedelta(days=days - 1))))
    return out


def footfall_on(day: date, indexes: list[tuple[date, date, int]]) -> float:
    """Composite footfall index for one day (100 = normal); overlapping events multiply."""
    level = 1.0
    for s, e, idx in indexes:
        if s <= day <= e:
            level *= idx / 100
    return level * 100


def week_footfall(start: date, end: date, indexes: list[tuple[date, date, int]]) -> int:
    days = (end - start).days + 1
    return round(sum(footfall_on(start + timedelta(days=i), indexes) for i in range(days)) / days)


def without(adj: Adjustments, signals: list[Signal], drop: set[str]) -> Adjustments:
    """The same adjustments with some signals' uplift removed (the others still apply)."""
    out = service.copy_adjustments(adj)
    keep = daily_uplift([s for s in signals if s.id not in drop])
    for s in signals:
        if s.id not in drop:
            continue
        d = s.start
        while d <= s.end:
            if d in keep:
                out.revenue_uplift[d] = keep[d]
            else:
                out.revenue_uplift.pop(d, None)
            d += timedelta(days=1)
    return out


def level_for(share: float, levels: dict) -> Level:
    if share >= levels["squeezed"]:
        return "squeezed"
    return "watch" if share >= levels["watch"] else "ok"


def visible(streets: list[dict], k_min: int) -> list[dict]:
    """k-anonymity: a street group is shown only with at least k_min businesses."""
    return [s for s in streets if s["businesses"] >= k_min]


# ---- Inputs ----------------------------------------------------------------------------
async def _inputs(db: Session, bank: BankClient, jinius: JiniusClient) -> service.Inputs:
    conn = active_connection(db)
    try:
        return await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e


def _city() -> dict:
    return load_data("nicosia_city.json")


# ---- Overview -------------------------------------------------------------------------
@router.get("/overview", response_model=OverviewOut)
async def overview(db: DbDep, bank: BankDep, jinius: JiniusDep, lang: LangQ = "en") -> OverviewOut:
    inputs = await _inputs(db, bank, jinius)
    return build_overview(inputs, service.adjustments_from_db(db, inputs), lang)


def build_overview(inputs: service.Inputs, adj: Adjustments, lang: Lang) -> OverviewOut:
    city, settings = _city(), get_settings()
    today, signals = inputs.today, inputs.signals
    horizon_end = today + timedelta(days=HORIZON_DAYS - 1)
    ids = {s.id for s in signals}

    full = sales_by_day(service.run(inputs, adj))
    normal = sales_by_day(service.run(inputs, without(adj, signals, ids)))

    weeks = []
    indexes = [(s.start, s.end, s.footfall_index) for s in signals]
    for s, e in week_buckets(today):
        exp = sum(v for d, v in full.items() if s <= d <= e)
        nor = sum(v for d, v in normal.items() if s <= d <= e)
        weeks.append(
            Week(
                start=s,
                end=e,
                footfall_index=week_footfall(s, e, indexes),
                expected_sales_cents=exp,
                normal_sales_cents=nor,
                effect_cents=exp - nor,
            )
        )

    total_full, total_normal = sum(full.values()), sum(normal.values())
    events: list[CityEvent] = []
    for sig in signals:
        meta = city["event_meta"].get(sig.id, {})
        one = sales_by_day(service.run(inputs, without(adj, signals, {sig.id})))
        events.append(
            CityEvent(
                id=sig.id,
                kind=meta.get("kind", "festival"),
                name=sig.name_el if lang == "el" else sig.name,
                place=_pick(meta, "place", lang) if meta else "",
                start=sig.start,
                end=sig.end,
                source=_pick(meta, "source", lang) if meta else _pick(city, "source_label", lang),
                in_forecast=True,
                footfall_index=sig.footfall_index,
                uplift=sig.uplift,
                effect_cents=total_full - sum(one.values()),
            )
        )
    for n in city["notices"]:
        s, e = date.fromisoformat(n["start"]), date.fromisoformat(n["end"])
        if e < today or s > horizon_end:
            continue
        events.append(
            CityEvent(
                id=n["id"],
                kind=n["kind"],
                name=_pick(n, "name", lang),
                place=_pick(n, "place", lang),
                start=s,
                end=e,
                source=_pick(n, "source", lang),
                in_forecast=False,
                footfall_index=None,
                uplift=None,
                effect_cents=None,
            )
        )
    events.sort(key=lambda ev: (ev.start, ev.id))

    shop = city["shop"]
    return OverviewOut(
        today=today,
        horizon_end=horizon_end,
        lang=lang,
        sample=True,
        source_label=_pick(city, "source_label", lang),
        source_note=city["source"],
        shop=Shop(
            street=_pick(shop, "street", lang),
            area=_pick(shop, "area", lang),
            sector=settings.business_sector,
        ),
        signal_enabled=bool(signals),
        weeks=weeks,
        events=events,
        expected_sales_cents=total_full,
        normal_sales_cents=total_normal,
        total_effect_cents=total_full - total_normal,
        suggestions=suggestions(events, lang),
    )


TEXT: dict[str, dict[str, str]] = {
    "en": {
        "up.title": "{name} ({span}): {pct} expected sales",
        "up.body": (
            "About {money} more in takings. Stock up before it starts: Pyxis's Payments agent "
            "times your supplier payments through Bank of Cyprus so cash doesn't run tight."
        ),
        "up.cta": "See your cash flow",
        "jinius.title": "A pre-order page on Jinius Marketplace",
        "jinius.body": (
            "Take orders ahead for the market weeks ({span}) and New Year's vasilopita. "
            "Marketplace sales flow straight into Pyxis's forecast."
        ),
        "jinius.cta": "See suppliers & offers",
        "down.title": "{name} ({span}): {pct} expected sales",
        "down.body": (
            "About {money} less in takings. Offer delivery or Jinius pick-up; if cash gets "
            "tight, Bank of Cyprus financing covers the dip."
        ),
        "down.cta": "See financing",
        "move": (
            "{name} ({span}) land in the weakest weeks of the year. They touch {businesses} "
            "businesses on {streets} streets, and about {tight} of them would drop below their "
            "cash buffer. Move the works to March, or support the street (delivery access, free "
            "short-stay parking) while they last."
        ),
        "promote": (
            "{name} ({span}) lifts {businesses} businesses on {streets} streets: the best time "
            "to promote the old town."
        ),
        "target": (
            "Target support at {names}: that's where the most businesses are squeezed for cash "
            "in the next 13 weeks."
        ),
    },
    "el": {
        "up.title": "{name} ({span}): {pct} αναμενόμενες πωλήσεις",
        "up.body": (
            "Περίπου {money} περισσότερες εισπράξεις. Εφοδιαστείτε από πριν: ο πράκτορας "
            "Πληρωμών της Pyxis προγραμματίζει τις πληρωμές προμηθευτών μέσω Τράπεζας Κύπρου, "
            "ώστε να μη στενέψουν τα ταμειακά σας."
        ),
        "up.cta": "Δείτε τις ταμειακές ροές",
        "jinius.title": "Σελίδα προπαραγγελιών στο Jinius Marketplace",
        "jinius.body": (
            "Δεχτείτε παραγγελίες από πριν για τις εβδομάδες της αγοράς ({span}) και για τη "
            "βασιλόπιτα. Οι πωλήσεις του Marketplace μπαίνουν κατευθείαν στην πρόβλεψη της Pyxis."
        ),
        "jinius.cta": "Δείτε προμηθευτές & προσφορές",
        "down.title": "{name} ({span}): {pct} αναμενόμενες πωλήσεις",
        "down.body": (
            "Περίπου {money} λιγότερες εισπράξεις. Προσφέρετε παράδοση ή παραλαβή μέσω Jinius. "
            "Αν στενέψουν τα ταμειακά, η χρηματοδότηση της Τράπεζας Κύπρου καλύπτει το κενό."
        ),
        "down.cta": "Δείτε τη χρηματοδότηση",
        "move": (
            "{name} ({span}): πέφτουν στις πιο αδύναμες εβδομάδες του χρόνου. Αγγίζουν "
            "{businesses} επιχειρήσεις σε {streets} δρόμους, και περίπου {tight} από αυτές θα "
            "πέσουν κάτω από το ταμειακό τους απόθεμα. Μεταφέρετε τα έργα στον Μάρτιο ή στηρίξτε "
            "τον δρόμο (πρόσβαση για τροφοδοσία, δωρεάν σύντομη στάθμευση) όσο κρατούν."
        ),
        "promote": (
            "{name} ({span}): στηρίζει {businesses} επιχειρήσεις σε {streets} δρόμους. "
            "Η καλύτερη στιγμή για να προβληθεί η παλιά πόλη."
        ),
        "target": (
            "Στοχευμένη στήριξη: {names}. Εκεί πιέζονται ταμειακά οι περισσότερες επιχειρήσεις "
            "τις επόμενες 13 εβδομάδες."
        ),
    },
}


def _t(lang: Lang, key: str, **kw: object) -> str:
    return TEXT[lang][key].format(**kw)


def suggestions(events: list[CityEvent], lang: Lang) -> list[Suggestion]:
    """Two or three things to do about the city calendar, tied to Bank of Cyprus and Jinius."""
    modelled = [e for e in events if e.in_forecast and e.effect_cents is not None]
    up = max(modelled, key=lambda e: e.effect_cents or 0, default=None)
    down = min(modelled, key=lambda e: e.effect_cents or 0, default=None)
    out: list[Suggestion] = []
    for ev, key, partner, href in (
        (up, "up", "boc", "/cashflow"),
        (down, "down", "boc", "/financing"),
    ):
        cents = (ev.effect_cents or 0) if ev else 0
        if not ev or (cents <= 0 if key == "up" else cents >= 0):
            continue
        kw = {
            "name": ev.name,
            "span": _span(ev.start, ev.end, lang),
            "pct": _pct(ev.uplift or 0, lang),
            "money": eur(abs(cents), lang),
        }
        out.append(
            Suggestion(
                id=f"city-{key}",
                partner=partner,  # type: ignore[arg-type]
                title=_t(lang, f"{key}.title", **kw),
                body=_t(lang, f"{key}.body", **kw),
                href=href,
                cta=_t(lang, f"{key}.cta"),
            )
        )
        if key == "up":
            out.append(
                Suggestion(
                    id="city-jinius",
                    partner="jinius",
                    title=_t(lang, "jinius.title"),
                    body=_t(lang, "jinius.body", **kw),
                    href="/offers",
                    cta=_t(lang, "jinius.cta"),
                )
            )
    return out


# ---- Municipality ---------------------------------------------------------------------
@router.get("/municipality", response_model=MunicipalityOut)
async def municipality(
    db: DbDep, bank: BankDep, jinius: JiniusDep, lang: LangQ = "en"
) -> MunicipalityOut:
    inputs = await _inputs(db, bank, jinius)
    return build_municipality(inputs.today, inputs.signals, lang)


def _pressure(start: date, end: date, cfg: dict, vat_dues: list[date]) -> float:
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    p = 0.0
    if sum(d.month == 1 for d in days) * 2 > len(days):
        p += cfg["january_low_season"]
    if any(d in vat_dues for d in days):
        p += cfg["vat_due_week"]
    month, day = (int(x) for x in cfg["thirteenth_salary_day"].split("-"))
    if any(d.month == month and d.day == day for d in days):
        p += cfg["thirteenth_salary_week"]
    return p


def build_municipality(today: date, signals: list[Signal], lang: Lang) -> MunicipalityOut:
    city = _city()
    cohort = city["cohort"]
    k_min = int(cohort["k_min"])
    shown = visible(cohort["streets"], k_min)
    hidden = len(cohort["streets"]) - len(shown)
    vat_dues = [date.fromisoformat(p["due"]) for p in load_data("vat_calendar.json")["periods"]]
    buckets = week_buckets(today)
    your = city["shop"]["street_id"]

    def street_indexes(street_id: str) -> list[tuple[date, date, int]]:
        out = []
        for sig in signals:
            meta = city["event_meta"].get(sig.id)
            idx = meta["streets"].get(street_id) if meta else None
            if idx:
                out.append((sig.start, sig.end, idx))
        return out

    streets: list[Street] = []
    for st in shown:
        indexes = street_indexes(st["id"])
        weeks = []
        for s, e in buckets:
            ff = week_footfall(s, e, indexes)
            share = st["base_tight"] + _pressure(s, e, cohort["pressure"], vat_dues)
            share -= (ff / 100 - 1) * st["sensitivity"]
            share = min(0.9, max(0.02, share))
            weeks.append(
                StreetWeek(
                    start=s,
                    footfall_index=ff,
                    tight_pct=round(share * 100),
                    tight_count=round(share * st["businesses"]),
                    level=level_for(share, cohort["levels"]),
                )
            )
        worst = max(weeks, key=lambda w: (w.tight_pct, -w.start.toordinal()))
        streets.append(
            Street(
                id=st["id"],
                name=_pick(st, "name", lang),
                district=_pick(st, "district", lang),
                businesses=st["businesses"],
                is_your_street=st["id"] == your,
                weeks=weeks,
                worst_week=worst.start,
                worst_tight_pct=worst.tight_pct,
                squeezed_weeks=sum(w.level == "squeezed" for w in weeks),
            )
        )
    streets.sort(key=lambda s: (-s.worst_tight_pct, -s.squeezed_weeks, s.name))

    shown_ids = {s["id"]: s for s in shown}
    reach: list[EventReach] = []
    for sig in signals:
        meta = city["event_meta"].get(sig.id)
        if not meta:
            continue
        hit = [sid for sid, idx in meta["streets"].items() if sid in shown_ids and idx != 100]
        reach.append(
            EventReach(
                id=sig.id,
                kind=meta["kind"],
                name=sig.name_el if lang == "el" else sig.name,
                start=sig.start,
                end=sig.end,
                streets=len(hit),
                businesses=sum(shown_ids[sid]["businesses"] for sid in hit),
                street_ids=hit,
                direction="up" if sig.footfall_index >= 100 else "down",
            )
        )

    return MunicipalityOut(
        today=today,
        lang=lang,
        sample=True,
        source_label=_pick(city, "source_label", lang),
        cohort_note=cohort["note"],
        k_min=k_min,
        businesses=sum(s["businesses"] for s in shown),
        streets_shown=len(shown),
        groups_hidden=hidden,
        week_starts=[s for s, _ in buckets],
        streets=streets,
        events=reach,
        insights=insights(streets, reach, lang),
    )


def _overlaps(w: StreetWeek, r: EventReach) -> bool:
    return w.start <= r.end and r.start <= w.start + timedelta(days=6)


def insights(streets: list[Street], reach: list[EventReach], lang: Lang) -> list[Insight]:
    """What the Municipality could do: time roadworks, promote events, target support."""
    out: list[Insight] = []
    by_id = {s.id: s for s in streets}
    for r in (r for r in reach if r.direction == "down"):
        hit = [by_id[i] for i in r.street_ids if i in by_id]
        tight = sum(
            max((w.tight_count for w in s.weeks if _overlaps(w, r)), default=0) for s in hit
        )
        text = _t(
            lang,
            "move",
            name=r.name,
            span=_span(r.start, r.end, lang),
            businesses=r.businesses,
            streets=r.streets,
            tight=tight,
        )
        out.append(Insight(id=f"move-{r.id}", text=text))
    ups = sorted((r for r in reach if r.direction == "up"), key=lambda r: (-r.businesses, r.start))
    if ups:
        r = ups[0]
        text = _t(
            lang,
            "promote",
            name=r.name,
            span=_span(r.start, r.end, lang),
            businesses=r.businesses,
            streets=r.streets,
        )
        out.append(Insight(id=f"promote-{r.id}", text=text))
    squeezed = [s for s in streets if s.squeezed_weeks]
    if squeezed:
        names = ", ".join(s.name for s in squeezed[:3])
        out.append(Insight(id="target-support", text=_t(lang, "target", names=names)))
    return out
