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

import secrets
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, locks, metrics
from app.agents.financing import APR as BRIDGE_APR
from app.agents.text import MONTHS_EL, MONTHS_EN, eur
from app.config import get_settings
from app.data import load_data
from app.db import get_db
from app.forecast import service
from app.forecast.engine import HORIZON_DAYS, Adjustments, Forecast
from app.integrations.bank.base import BankClient, PaymentRequest, PaymentStatus
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jinius.base import JiniusClient
from app.models import AuditLog
from app.routers.bank import _bank_error, active_connection
from app.signals import city_extras, city_fees, city_life, roadworks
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


# ---- What you owe the city ------------------------------------------------------------
PayerQ = Annotated[city_fees.Payer, Query()]


@router.get("/fees", response_model=city_fees.FeesOut)
def fees(db: DbDep, lang: LangQ = "en", payer: PayerQ = "business") -> city_fees.FeesOut:
    """Nicosia Municipality's yearly fees as upcoming payments (not added to the forecast)."""
    active_connection(db, "personal" if payer == "household" else "business")
    return city_fees.build(get_settings().today(), payer, lang, city_fees.payments(db))


class PayIn(BaseModel):
    method: city_fees.Method


@router.post("/fees/{fee_id}/pay", response_model=city_fees.FeeItem)
async def pay_fee(fee_id: str, body: PayIn, db: DbDep, bank: BankDep) -> city_fees.FeeItem:
    """After the owner's approval tap: schedule a Bank of Cyprus payment for the due date, or
    create a JCC card link. Audited (`city.fee.pay`); never touches the forecast."""
    row = city_fees.find_item(fee_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Unknown fee")
    payer = row["payer"]
    conn = active_connection(db, "personal" if payer == "household" else "business")
    locks.hold(db, f"city-fee:{fee_id}")  # a double tap can't schedule it twice
    paid = city_fees.payments(db)
    if fee_id in paid and paid[fee_id].method == "boc":
        raise HTTPException(status_code=409, detail="Already scheduled")
    data = city_fees.fees_data()
    due = date.fromisoformat(row["due"])
    details: dict = {"method": body.method, "amount_cents": row["amount_cents"], "due": row["due"]}
    if body.method == "boc":
        try:
            accounts = await bank.list_accounts(conn.subscription_id)
            account = next((a for a in accounts if a.type.upper() == "CURRENT"), accounts[0])
            result = await metrics.track_payment(
                "city_fee",
                bank.submit_bulk_payment(
                    [
                        PaymentRequest(
                            debtor_account_id=account.account_id,
                            creditor_name=data["payee"]["name"],
                            creditor_account_id=data["payee"]["iban"],
                            amount_cents=row["amount_cents"],
                            reference=f"{row['name']} {row['period']}"[:35],
                            execution_date=due,
                            end_to_end_id=fee_id,
                        )
                    ],
                    subscription_id=conn.subscription_id,
                ),
            )
        except BankApiError as e:
            raise _bank_error(e) from e
        except (IndexError, NotImplementedError) as e:
            raise HTTPException(status_code=409, detail="This account can't make payments") from e
        if result.status == PaymentStatus.REJECTED:
            raise HTTPException(status_code=502, detail="The bank rejected the payment")
        details |= {
            "reference": result.bank_reference or result.batch_id,
            "batch_id": result.batch_id,
            "execution_date": due.isoformat(),
        }
        summary = f"Scheduled {row['name']} ({eur(row['amount_cents'])}) to Nicosia Municipality"
        summary_el = (
            f"Προγραμματίστηκε: {row['name_el']} ({eur(row['amount_cents'], 'el')}) "
            "προς τον Δήμο Λευκωσίας"
        )
    else:
        link = city_fees.jcc_link(fee_id, row["amount_cents"])
        details |= {"reference": f"JCC-{secrets.token_hex(3).upper()}", "pay_url": link}
        summary = f"JCC card link for {row['name']} ({eur(row['amount_cents'])})"
        summary_el = f"Σύνδεσμος κάρτας JCC: {row['name_el']} ({eur(row['amount_cents'], 'el')})"
    audit.record(
        db,
        actor="user",
        action=city_fees.PAY_ACTION,
        entity_type="city_fee",
        entity_id=fee_id,
        summary=summary,
        summary_el=summary_el,
        details=details,
    )
    db.commit()
    out = city_fees.build(get_settings().today(), payer, "en", city_fees.payments(db))
    return next(i for i in out.items if i.id == fee_id)


# ---- Roadworks policy simulator -------------------------------------------------------
ShiftQ = Annotated[int, Query(ge=-52, le=52)]


def _bridge_requests(db: Session) -> list[roadworks.BridgeRequest]:
    rows = db.scalars(
        select(AuditLog).where(AuditLog.action.in_(roadworks.BRIDGE_ACTIONS)).order_by(AuditLog.id)
    ).all()
    out = []
    for r in rows:
        d = r.details or {}
        out.append(
            roadworks.BridgeRequest(
                ref=r.entity_id or "",
                audience=d.get("audience", "shop"),
                works_id=d.get("works_id", ""),
                shift_weeks=int(d.get("shift_weeks", 0)),
                amount_cents=int(d.get("amount_cents", 0)),
                businesses=int(d.get("businesses", 0)),
                at=r.created_at.isoformat() if r.created_at else "",
            )
        )
    return out


def shop_offer(inputs: service.Inputs, adj: Adjustments, works: dict) -> roadworks.ShopOffer | None:
    """A Bank of Cyprus roadworks bridge for the shop, sized to what the works (as planned) take
    off its expected sales in the forecast. Only when the works touch the shop's street."""
    from app.routers.financing import monthly_payment

    street = _city()["shop"]["street_id"]
    sig = next((s for s in inputs.signals if s.id == works.get("signal_id")), None)
    if sig is None or works["streets"].get(street, 100) >= 100:
        return None
    full = sum(sales_by_day(service.run(inputs, adj)).values())
    without_works = sum(
        sales_by_day(service.run(inputs, without(adj, inputs.signals, {sig.id}))).values()
    )
    lost = without_works - full
    if lost <= 0:
        return None
    cfg = roadworks.works_data()["bridge"]
    amount = max(int(cfg["min_cents"]), roadworks.round_up(lost, int(cfg["round_to_cents"])))
    term = int(cfg["term_months"])
    return roadworks.ShopOffer(
        product=cfg["product"],
        amount_cents=amount,
        term_months=term,
        apr=BRIDGE_APR,
        monthly_cents=monthly_payment(amount, BRIDGE_APR, term),
        lost_sales_cents=lost,
        start=sig.start,
        end=sig.end,
    )


@router.get("/roadworks", response_model=roadworks.RoadworksOut)
async def roadworks_sim(
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    lang: LangQ = "en",
    works_id: Annotated[str, Query(max_length=60)] = "roadworks-onasagorou-2027",
    shift_weeks: ShiftQ = 0,
) -> roadworks.RoadworksOut:
    works = roadworks.find_works(works_id)
    if works is None:
        raise HTTPException(status_code=404, detail="Unknown works item")
    inputs = await _inputs(db, bank, jinius)
    offer = shop_offer(inputs, service.adjustments_from_db(db, inputs), works)
    return roadworks.simulate(
        inputs.today, inputs.signals, works_id, shift_weeks, lang, offer, _bridge_requests(db)
    )


class BridgeIn(BaseModel):
    works_id: str = Field(max_length=60)
    shift_weeks: int = Field(default=0, ge=-52, le=52)
    audience: Literal["shop", "street"] = "shop"


@router.post("/roadworks/bridge", response_model=roadworks.BridgeRequest)
async def roadworks_bridge(
    body: BridgeIn, db: DbDep, bank: BankDep, jinius: JiniusDep
) -> roadworks.BridgeRequest:
    """Proposal only: the shop asks Bank of Cyprus for its roadworks bridge offer, or the
    Municipality asks the bank to offer one to the affected businesses (counted with k = 5).
    Nothing is lent or paid here, and the forecast doesn't change. Audited."""
    works = roadworks.find_works(body.works_id)
    if works is None:
        raise HTTPException(status_code=404, detail="Unknown works item")
    inputs = await _inputs(db, bank, jinius)
    if body.audience == "shop":
        offer = shop_offer(inputs, service.adjustments_from_db(db, inputs), works)
        if offer is None:
            raise HTTPException(status_code=409, detail="These works don't touch your street")
        amount, businesses = offer.amount_cents, 1
    else:
        sim = roadworks.simulate(
            inputs.today, inputs.signals, body.works_id, body.shift_weeks, "en"
        )
        scen = sim.moved
        amount, businesses = scen.bridge_cents, scen.below_buffer
    ref = f"RWB-{inputs.today:%y%m%d}-{secrets.token_hex(2).upper()}"
    action = roadworks.BRIDGE_ACTIONS[0 if body.audience == "shop" else 1]
    name = works["name"]
    if body.audience == "shop":
        summary = f"Asked Bank of Cyprus for a roadworks bridge ({eur(amount)}): {name}"
        summary_el = f"Αίτημα για γέφυρα οδικών έργων ({eur(amount, 'el')}): {works['name_el']}"
    else:
        summary = (
            f"Proposed a Bank of Cyprus roadworks bridge for {businesses} affected businesses "
            f"({eur(amount)}): {name}"
        )
        summary_el = (
            f"Πρόταση για γέφυρα οδικών έργων της Τράπεζας Κύπρου σε {businesses} επηρεαζόμενες "
            f"επιχειρήσεις ({eur(amount, 'el')}): {works['name_el']}"
        )
    entry = audit.record(
        db,
        actor="user",
        action=action,
        entity_type="roadworks_bridge",
        entity_id=ref,
        summary=summary,
        summary_el=summary_el,
        details={
            "audience": body.audience,
            "works_id": body.works_id,
            "shift_weeks": body.shift_weeks,
            "amount_cents": amount,
            "businesses": businesses,
            "status": "proposed",
        },
    )
    db.commit()
    return roadworks.BridgeRequest(
        ref=ref,
        audience=body.audience,
        works_id=body.works_id,
        shift_weeks=body.shift_weeks,
        amount_cents=amount,
        businesses=businesses,
        at=entry.created_at.isoformat() if entry.created_at else "",
    )


# ---- Live from Nicosia open data ------------------------------------------------------
class LiveEvent(BaseModel):
    name: str  # as published (Greek)
    start: date
    end: date
    time: str
    venue: str
    url: str


class LiveOut(BaseModel):
    today: date
    live: bool  # True only when CITY_LIVE=true and a feed answered
    events: list[LiveEvent]
    events_source: dict[str, str | bool]
    closures_total: int
    closures_near_shop: list[roadworks.Closure]
    closures_source: dict[str, str | bool]


SHOP_POINT = (35.170634, 33.361241)  # "Ledra & Onasagorou Streets" in the open data


@router.get("/live", response_model=LiveOut)
def live(db: DbDep, lang: LangQ = "en") -> LiveOut:
    """Real Nicosia data around the shop: the Municipality's events calendar and Waze road
    closures (snapshot by default; refreshed with CITY_LIVE=true). Context only: the forecast
    keeps using the labelled sample footfall events."""
    active_connection(db)
    from app.signals import nicosia_open_data as od

    data = od.open_data()
    today = get_settings().today()
    ev = data["datasets"].get("events", {})
    rows = [e for e in ev.get("items", []) if date.fromisoformat(e["end"]) >= today]
    seen: set[tuple[str, str]] = set()
    events = []
    for e in sorted(rows, key=lambda e: (e["start"], e["time"])):
        key = (e["name_el"], e["venue_el"])
        if key in seen:
            continue  # the feed repeats multi-day events once per day
        seen.add(key)
        events.append(
            LiveEvent(
                name=e["name_el"],
                start=date.fromisoformat(e["start"]),
                end=date.fromisoformat(e["end"]),
                time=e["time"],
                venue=e["venue_el"],
                url=e["url"],
            )
        )
    return LiveOut(
        today=today,
        live=bool(data.get("live")),
        events=events[:8],
        events_source={
            "title": ev.get("title", ""),
            "url": ev.get("feed_url", ""),
            "licence": data["licence"],
            "fetched": ev.get("fetched", data["fetched"]),
            "live": bool(data.get("live")),
        },
        closures_total=len(data["datasets"].get("road_closures", {}).get("items", [])),
        closures_near_shop=roadworks.nearby_closures(SHOP_POINT, data, within_m=1200),
        closures_source=roadworks.closures_source(data),
    )


# ---- Weather risk (N6): a separate note, never inside the base forecast ----------------
@router.get("/weather", response_model=city_extras.WeatherOut)
async def weather(
    db: DbDep, bank: BankDep, jinius: JiniusDep, lang: LangQ = "en"
) -> city_extras.WeatherOut:
    inputs = await _inputs(db, bank, jinius)
    f = service.run(inputs, service.adjustments_from_db(db, inputs))
    card: dict[date, int] = {}
    total_sales = total_card = 0
    for e in f.events:
        if e.category in SALES:
            total_sales += e.amount_cents
        if e.category == "card_sales":
            total_card += e.amount_cents
            sale_day = e.date - timedelta(days=1)  # card takings land the next day
            card[sale_day] = card.get(sale_day, 0) + e.amount_cents
    gross = total_sales / total_card if total_card else 1.0
    takings = {d: round(v * gross) for d, v in card.items()}
    street = _city()["shop"]["street_id"]
    meta = _city()["event_meta"]
    event_days: set[date] = set()
    for sig in inputs.signals:
        idx = meta.get(sig.id, {}).get("streets", {}).get(street, sig.footfall_index)
        if idx and idx > 100:
            d = sig.start
            while d <= sig.end:
                event_days.add(d)
                d += timedelta(days=1)
    return city_extras.weather_risk(inputs.today, takings, event_days, lang)


# ---- Parking pricing (N5): "Automated parking pricing based on traffic data" ------------
@router.get("/parking-pricing", response_model=city_extras.ParkingOut)
async def parking_pricing(
    db: DbDep, bank: BankDep, jinius: JiniusDep, lang: LangQ = "en"
) -> city_extras.ParkingOut:
    inputs = await _inputs(db, bank, jinius)
    return city_extras.parking_pricing(inputs.today, inputs.signals, lang)


# ---- Bus and bike nudge for the household (N7) ------------------------------------------
@router.get("/mobility", response_model=city_extras.MobilityOut)
def mobility(db: DbDep, lang: LangQ = "en") -> city_extras.MobilityOut:
    from app.personal import engine as personal

    active_connection(db, "personal")
    today = get_settings().today("personal")
    return city_extras.mobility(personal.scenario(today).transactions, today, lang)


# ---- Smart Nicosia inside the business: stock and staffing tips, chart bands -------------
@router.get("/prep", response_model=city_life.PrepOut)
async def prep(
    db: DbDep, bank: BankDep, jinius: JiniusDep, lang: LangQ = "en"
) -> city_life.PrepOut:
    """The city events already in the forecast, as one line for Home, bands for the cash-flow
    chart and stock/staffing tips for Inventory and Staff. Read only."""
    inputs = await _inputs(db, bank, jinius)
    return city_life.prep(inputs.today, inputs.signals, get_settings().business_sector, lang)


# ---- Smart Nicosia for a resident (personal account) -------------------------------------
@router.get("/resident", response_model=city_life.ResidentOut)
def resident(db: DbDep, lang: LangQ = "en") -> city_life.ResidentOut:
    from app.personal import engine as personal

    active_connection(db, "personal")
    today = get_settings().today("personal")
    return city_life.resident(db, personal.scenario(today).transactions, today, lang)


@router.post("/resident/local/{shop_id}/order", response_model=city_life.LocalShop)
def order_local(shop_id: str, db: DbDep, lang: LangQ = "en") -> city_life.LocalShop:
    """After the user's tap: send an order to a local Nicosia shop on the Jinius Marketplace
    (mocked: the marketplace has no order API yet). Audited (`city.local.order`)."""
    shop = city_life.find_shop(shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="Unknown shop")
    active_connection(db, "personal")
    if shop_id in city_life.orders(db):
        raise HTTPException(status_code=409, detail="Already ordered")
    ref = f"JM-{secrets.token_hex(3).upper()}"
    amount = shop["basket_cents"]
    audit.record(
        db,
        actor="user",
        action=city_life.ORDER_ACTION,
        entity_type="local_order",
        entity_id=shop_id,
        summary=f"Ordered from {shop['name']} on Jinius ({eur(amount)}), pick up {shop['pickup']}",
        summary_el=(
            f"Παραγγελία από {shop['name_el']} μέσω Jinius ({eur(amount, 'el')}), "
            f"παραλαβή {shop['pickup_el']}"
        ),
        details={
            "reference": ref,
            "amount_cents": amount,
            "channel": "jinius_marketplace",
            "mock": True,
        },
    )
    db.commit()
    return next(s for s in city_life.shops(lang, city_life.orders(db)) if s.id == shop_id)


# ---- Economic pulse of Nicosia (N4): weekly anonymised PDF for the Municipality ---------
@router.get(
    "/pulse.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def pulse_pdf(db: DbDep, bank: BankDep, jinius: JiniusDep, lang: LangQ = "en") -> Response:
    from app.reports_pdf.pulse import render_pulse

    inputs = await _inputs(db, bank, jinius)
    muni = build_municipality(inputs.today, inputs.signals, lang)
    works = [
        roadworks.simulate(inputs.today, inputs.signals, w["id"], 0, lang)
        for w in roadworks.works_data()["works"]
    ]
    parking = city_extras.parking_pricing(inputs.today, inputs.signals, lang)
    pdf = render_pulse(muni, works, parking, lang, inputs.today)
    audit.record(
        db,
        actor="user",
        action="city.pulse.export",
        entity_type="city_pulse",
        entity_id=inputs.today.isoformat(),
        summary="Exported the Economic pulse of Nicosia (PDF)",
        summary_el="Εξαγωγή του Οικονομικού παλμού της Λευκωσίας (PDF)",
        details={"lang": lang, "bytes": len(pdf), "k_min": muni.k_min},
    )
    db.commit()
    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="nicosia-pulse-{inputs.today:%Y-%m-%d}.pdf"'
            )
        },
    )
