# ruff: noqa: E501  (bilingual messages)
"""Business inventory: equipment and stock, the upcoming needs they create, and how to pay for
each one (cash with the buffer intact, a Bank of Cyprus loan when it isn't, buying or asking for
quotes through Jinius). Engine: app/inventory/engine.py.

Reads never change anything. Every write is the owner's tap on a proposal and is audited:
- pay from cash: a payment in the plan on the date the Payments agent picks (the only action that
  changes the forecast, and only after the tap);
- request quotes: the existing cost-cut switch (POST /offers/savings/{id}/switch) when there is
  one, otherwise a Jinius Tenders request from here;
- buy on Jinius: an order request to the Marketplace seller (not a payment);
- claim under warranty: a free fix;
- the loan quote is the loans feature's own endpoint (POST /loans/quote) when it is there.
409 without a bank connection, like the other routes.
"""

from __future__ import annotations

import importlib.util
import re
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app import audit
from app.agents.text import day, eur
from app.db import get_db
from app.forecast import service
from app.funds import LocalizedError
from app.integrations.bank.base import BankClient
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client, get_offers_provider
from app.integrations.jinius.base import (
    JiniusClient,
    JiniusUnavailable,
    TenderInvitee,
    TenderRequest,
)
from app.integrations.offers.base import Offer, OffersProvider
from app.inventory import engine
from app.inventory import state as inv_state
from app.jinius_hub import state as jinius_local
from app.models import GrowthState, PlanAdjustment
from app.offers import engine as offers_engine
from app.routers.afford import MIN_FLOOR_CENTS, _buffer
from app.routers.bank import _bank_error, active_connection

router = APIRouter(prefix="/inventory", tags=["inventory"])

DbDep = Annotated[Session, Depends(get_db)]
BankDep = Annotated[BankClient, Depends(get_bank_client)]
JiniusDep = Annotated[JiniusClient, Depends(get_jinius_client)]
OffersDep = Annotated[OffersProvider, Depends(get_offers_provider)]

Condition = Literal["new", "good", "fair", "worn", "poor"]
MAX_CENTS = 100_000_000_00
SOURCE_NOTE = (
    "Jinius Marketplace listings are the demo catalogue (fictional sellers, invented prices) until the "
    "Jinius API is shared. Loan figures are indicative; the lending decision is the bank's."
)
SOURCE_NOTE_EL = (
    "Οι αγγελίες του Jinius Marketplace είναι ο κατάλογος επίδειξης (φανταστικοί πωλητές, ενδεικτικές "
    "τιμές) μέχρι να διατεθεί το API του Jinius. Τα ποσά των δανείων είναι ενδεικτικά· την απόφαση την παίρνει η τράπεζα."
)


# ---- Context ------------------------------------------------------------------------------------
def _module_present(name: str) -> bool:
    """Is a neighbour feature there (e.g. app.routers.loans)? Its endpoint is used when it is."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


async def _inputs(db: Session, bank: BankClient, jinius: JiniusClient) -> service.Inputs:
    conn = active_connection(db)
    try:
        return await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e


def _business_offers(provider: OffersProvider) -> list[Offer]:
    return [
        o
        for o in provider.catalogue()
        if o.workspace in ("business", "both") and o.marketplace == "jinius"
    ]


def _current_for(category: str | None) -> Offer | None:
    if not category:
        return None
    for c in offers_engine._current_raw():
        if c["workspace"] == "business" and c["category"] == category:
            return Offer(**{k: v for k, v in c.items() if k in Offer.model_fields})
    return None


def _growth_oven_applied(db: Session) -> bool:
    row = db.get(GrowthState, 1)
    app_ = (row.data or {}).get("application") if row else None
    return bool(app_ and "oven" in (app_.get("levers") or []))


def _business_savings(db: Session, provider: OffersProvider) -> list[dict[str, Any]]:
    try:
        from app.routers.offers import read_state, savings_for  # noqa: PLC0415

        return savings_for(db, provider, "business", read_state(db))["items"]
    except Exception:  # noqa: BLE001  (a broken neighbour must not break this page)
        return []


def _rows(data: dict[str, Any], inputs: service.Inputs) -> tuple[list[dict], list[dict]]:
    today = inputs.today
    assets = [engine.asset_out(a, today) for a in data["assets"]]
    stock = [engine.stock_out(s, inputs.history, inputs.bills, today) for s in data["stock"]]
    return assets, stock


async def _oven_payback() -> int | None:
    """The growth plan's own payback for the oven (GET /financing/growth, in-process), so the
    inventory and the growth plan say the same thing. None if it can't be read."""
    try:
        import httpx  # noqa: PLC0415

        from app.main import app  # noqa: PLC0415

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://internal") as client:
            res = await client.get("/financing/growth", timeout=10)
        if res.status_code != 200:
            return None
        return res.json().get("summary", {}).get("payback_months")
    except Exception:  # noqa: BLE001  (a broken neighbour must not break this page)
        return None


PRIMARY = {"free_fix": "free_fix", "cash": "cash", "cash_tight": "cash", "loan": "loan",
           "in_plan": "jinius_tender", "gap_first": "fix_gap"}  # fmt: skip


def _build_needs(
    db: Session,
    inputs: service.Inputs,
    provider: OffersProvider,
    data: dict[str, Any],
    oven_payback: int | None = None,
) -> dict[str, Any]:
    today = inputs.today
    assets, stock = _rows(data, inputs)
    pool = _business_offers(provider)
    catalogue = {o.id: o for o in provider.catalogue()}
    raw = engine.detect_needs(assets, stock, inputs.bills, today, catalogue, oven_payback)
    rows = service.active_adjustments(db)
    fc = service.run(inputs, service.adjustments_from_rows(inputs, rows))
    balances = [p["balance_cents"] for p in fc.points]
    buffer = _buffer(db)
    floor = max(buffer, MIN_FLOOR_CENTS)
    quote_available = _module_present("app.routers.loans")
    savings = {s["category"]: s for s in _business_savings(db, provider)}
    actions = data.get("actions") or {}
    by_asset = {a["id"]: a for a in assets}
    by_stock = {s["id"]: s for s in stock}
    oven_applied = _growth_oven_applied(db)

    needs = []
    for n in raw:
        act = actions.get(n["id"]) or {}
        status = act.get("status", "open")
        if status == "paid" and act.get("date"):
            # The payment is in the plan now: judge the forecast as it is, on that day.
            n = n | {
                "in_forecast": True,
                "prefer": date.fromisoformat(act["date"]),
                "date": date.fromisoformat(act["date"]),
            }
        cost = int(n["cost_cents"])
        cash = None
        if cost > 0:
            cash = engine.cash_check(
                balances, today, cost, n["prefer"], n["window"], floor, n["in_forecast"]
            )
            en, el = engine.cash_words(cash, n, floor, buffer)
            cash |= {"text": en, "text_el": el, "floor_cents": floor}
        verdict = cash["verdict"] if cash else None
        options: list[dict[str, Any]] = []

        if n["kind"] == "warranty":
            options.append({
                "kind": "free_fix", "enabled": status == "open",
                "label": "Claim under warranty", "label_el": "Επισκευή με την εγγύηση",
                "method": "POST", "path": f"/inventory/needs/{n['id']}/claim", "body": {},
            })  # fmt: skip

        # Quotes via Jinius Tenders: the existing cost-cut switch first, else a tender from here.
        cat = n.get("category")
        if n["kind"] in ("service", "reorder") and cat:
            saving = savings.get(cat)
            if saving and saving.get("status") == "open":
                cand = saving["candidate"]
                options.append({
                    "kind": "jinius_tender", "enabled": status in ("open", "paid"), "free_fix": True,
                    "saving_id": saving["id"], "saving_year_cents": saving["saving_year_cents"],
                    "supplier": cand["supplier"], "unit_price_cents": cand["unit_price_cents"],
                    "unit": cand["unit"], "unit_el": cand["unit_el"],
                    "current_unit_price_cents": saving["current"]["unit_price_cents"],
                    "method": "POST", "path": f"/offers/savings/{saving['id']}/switch", "body": None,
                })  # fmt: skip
            elif saving and saving.get("status") == "switched":
                options.append({
                    "kind": "jinius_tender", "enabled": False, "requested": True, "free_fix": True,
                    "saving_id": saving["id"], "saving_year_cents": saving["saving_year_cents"],
                    "supplier": saving["candidate"]["supplier"], "method": "POST", "path": None, "body": None,
                })  # fmt: skip
            else:
                invitees = engine.tender_listings(cat, _current_for(cat), pool)
                if invitees:
                    requested = act.get("tender_id") is not None
                    options.append({
                        "kind": "jinius_tender", "enabled": not requested, "requested": requested,
                        "free_fix": False, "invitees": [o.supplier for o in invitees],
                        "tender_id": act.get("tender_id"),
                        "method": "POST", "path": f"/inventory/needs/{n['id']}/tender", "body": {},
                    })  # fmt: skip

        if cost > 0 and cash:
            options.append({
                "kind": "cash", "enabled": status == "open" and not n["in_forecast"] and engine.cash_allowed(verdict, cost),
                "in_plan": n["in_forecast"], "verdict": verdict, "date": cash["date"], "moved": cash["moved"],
                "amount_cents": cost, "method": "POST", "path": f"/inventory/needs/{n['id']}/pay",
                "body": {"date": cash["date"]},
            })  # fmt: skip

        # A loan only when no day in reach keeps the buffer, and it's worth a loan.
        # With the February squeeze still open, equipment still gets its own equipment loan (the
        # growth plan's way); stock and services wait for the plan instead of a loan each.
        loan_offered = (
            cost >= engine.LOAN_MIN_CENTS
            and not n["in_forecast"]
            and (
                verdict in ("no", "tight")
                or (verdict == "gap" and n.get("loan_kind") == "equipment")
            )
        )
        if loan_offered:
            loan = engine.loan_option(n, today)
            oven = n["kind"] == "replace" and by_asset.get(n["item_id"], {}).get("kind") == "oven"
            purpose = n["title"]
            options.append(loan | {
                "kind": "loan", "enabled": quote_available, "quote_available": quote_available,
                "growth_plan": oven, "growth_applied": oven and oven_applied,
                "method": "POST", "path": "/loans/quote" if quote_available else None,
                "body": {"workspace": "business", "purpose": purpose[:120], "amount_cents": cost},
                "note": None if quote_available else "Pre-approval opens here once Bank of Cyprus smart loans are switched on. The figures are the indicative terms on the Financing page.",
                "note_el": None if quote_available else "Η προέγκριση θα ανοίξει εδώ μόλις ενεργοποιηθούν τα έξυπνα δάνεια της Τράπεζας Κύπρου. Τα ποσά είναι οι ενδεικτικοί όροι της σελίδας Χρηματοδότηση.",
            })  # fmt: skip

        if n["kind"] == "replace":
            asset = by_asset.get(n["item_id"]) or {}
            listings = engine.replacement_listings(asset, pool)
            if listings:
                ordered = act.get("listing_id")
                options.append({
                    "kind": "jinius_buy", "enabled": status == "open", "ordered_listing_id": ordered,
                    "listings": listings, "method": "POST", "path": f"/inventory/needs/{n['id']}/order",
                    "body": {"listing_id": listings[0]["id"]},
                })  # fmt: skip

        if n["kind"] == "warranty":
            rec = "free_fix"
        elif n["in_forecast"]:
            rec = "in_plan"
        elif verdict == "yes":
            rec = "cash"
        elif loan_offered:
            rec = "loan"
        elif verdict == "unknown":
            rec = "later"
        elif verdict == "gap":
            rec = "gap_first"
        else:
            rec = "cash_tight"
        item = (
            by_asset.get(n["item_id"]) if n["item_type"] == "asset" else by_stock.get(n["item_id"])
        )
        days_away = (n["date"] - today).days
        # One word for the owner: OK (done or nothing to do), Now (within two weeks), Soon.
        if status != "open" or rec == "in_plan":
            level = "ok"
        else:
            level = "now" if days_away <= 14 else "soon"
        primary = PRIMARY.get(rec)
        if rec == "gap_first" and n["kind"] == "reorder":
            primary = "jinius_tender"  # ingredients can't wait for the plan: a cheaper quote first
        if primary not in (None, "fix_gap") and not any(
            o["kind"] == primary and (o.get("enabled") or o.get("requested")) for o in options
        ):
            primary = "fix_gap" if rec == "gap_first" else None
        needs.append({
            "id": n["id"], "kind": n["kind"], "item_type": n["item_type"], "item_id": n["item_id"],
            "item_name": (item or {}).get("name", ""), "item_name_el": (item or {}).get("name_el", ""),
            "title": n["title"], "title_el": n["title_el"], "why": n["why"], "why_el": n["why_el"],
            "plain": n["plain"], "plain_el": n["plain_el"], "level": level, "primary": primary,
            "date": n["date"].isoformat(), "days_away": days_away,
            "cost_cents": cost, "in_forecast": n["in_forecast"], "bill_id": n.get("bill_id"),
            "quantity": n.get("quantity"), "unit": n.get("unit"), "unit_el": n.get("unit_el"),
            "supplier": n.get("supplier") or n.get("provider"),
            "cash": cash, "recommendation": rec, "status": status, "options": options,
            "growth_plan": n["kind"] == "replace" and (item or {}).get("kind") == "oven",
        })  # fmt: skip

    open_needs = [x for x in needs if x["status"] == "open"]
    return {
        "today": today.isoformat(),
        "horizon_end": (today + timedelta(days=len(balances) - 1)).isoformat(),
        "balance_today_cents": fc.opening_balance_cents,
        "lowest_cents": fc.lowest_balance_cents,
        "lowest_date": fc.lowest_date.isoformat(),
        "buffer_cents": buffer,
        "floor_cents": floor,
        "loan_quote_available": quote_available,
        "needs": needs,
        "totals": {
            "count": len(needs),
            "open": len(open_needs),
            "cost_cents": sum(x["cost_cents"] for x in open_needs),
            "cash_ok": sum(
                1 for x in open_needs if x["recommendation"] in ("cash", "free_fix", "in_plan")
            ),
            "loans": sum(1 for x in open_needs if x["recommendation"] == "loan"),
        },
        "source_note": SOURCE_NOTE,
        "source_note_el": SOURCE_NOTE_EL,
    }


# ---- Reads --------------------------------------------------------------------------------------
@router.get("")
async def get_inventory(db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    inputs = await _inputs(db, bank, jinius)
    data = inv_state.read(db, inputs.today)
    assets, stock = _rows(data, inputs)
    return {
        "today": inputs.today.isoformat(),
        "assets": assets,
        "stock": stock,
        "totals": {
            "assets": len(assets),
            "book_value_cents": sum(a["book_value_cents"] for a in assets),
            "service_year_cents": sum(a["service_year_cents"] for a in assets),
            "stock_items": len(stock),
            "stock_value_cents": sum(s["value_cents"] for s in stock),
            "stock_to_reorder": sum(1 for s in stock if s["status"] == "reorder"),
        },
    }


@router.get("/needs")
async def get_needs(db: DbDep, bank: BankDep, jinius: JiniusDep, provider: OffersDep) -> dict:
    inputs = await _inputs(db, bank, jinius)
    return _build_needs(
        db, inputs, provider, inv_state.read(db, inputs.today), await _oven_payback()
    )


# ---- Edit equipment and stock -------------------------------------------------------------------
def _clean(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


class AssetIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    name_el: str | None = Field(default=None, max_length=120)
    kind: str = Field(default="other", pattern=r"^[a-z_]{1,24}$")
    category: str | None = Field(default=None, pattern=r"^[a-z_]{1,24}$")
    purchase_date: date
    purchase_price_cents: int = Field(ge=0, le=MAX_CENTS)
    expected_life_years: int = Field(ge=1, le=50)
    condition: Condition = "good"
    next_service: date | None = None
    service_interval_months: int | None = Field(default=None, ge=1, le=60)
    service_cost_cents: int = Field(default=0, ge=0, le=MAX_CENTS)
    service_provider: str | None = Field(default=None, max_length=120)
    warranty_until: date | None = None
    energy_kwh_day: float | None = Field(default=None, ge=0, le=10_000)
    issue: str | None = Field(default=None, max_length=300)
    issue_el: str | None = Field(default=None, max_length=300)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name the item")
        return v


class AssetPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    name_el: str | None = Field(default=None, max_length=120)
    purchase_date: date | None = None
    purchase_price_cents: int | None = Field(default=None, ge=0, le=MAX_CENTS)
    expected_life_years: int | None = Field(default=None, ge=1, le=50)
    condition: Condition | None = None
    next_service: date | None = None
    service_interval_months: int | None = Field(default=None, ge=1, le=60)
    service_cost_cents: int | None = Field(default=None, ge=0, le=MAX_CENTS)
    service_provider: str | None = Field(default=None, max_length=120)
    warranty_until: date | None = None
    energy_kwh_day: float | None = Field(default=None, ge=0, le=10_000)
    issue: str | None = Field(default=None, max_length=300)
    issue_el: str | None = Field(default=None, max_length=300)


class StockIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    name_el: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, pattern=r"^[a-z_]{1,24}$")
    unit: str = Field(default="unit", min_length=1, max_length=20)
    unit_el: str | None = Field(default=None, max_length=20)
    level: float = Field(ge=0, le=1_000_000)
    lead_days: int = Field(default=2, ge=0, le=90)
    safety_days: int = Field(default=2, ge=0, le=90)
    supplier: str | None = Field(default=None, max_length=120)
    unit_price_cents: int = Field(ge=1, le=MAX_CENTS)
    usage_per_day: float | None = Field(default=None, ge=0, le=1_000_000)
    reorder_point: float | None = Field(default=None, ge=0, le=1_000_000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name the item")
        return v


class StockPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    name_el: str | None = Field(default=None, max_length=120)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    unit_el: str | None = Field(default=None, max_length=20)
    level: float | None = Field(default=None, ge=0, le=1_000_000)
    lead_days: int | None = Field(default=None, ge=0, le=90)
    safety_days: int | None = Field(default=None, ge=0, le=90)
    supplier: str | None = Field(default=None, max_length=120)
    unit_price_cents: int | None = Field(default=None, ge=1, le=MAX_CENTS)
    usage_per_day: float | None = Field(default=None, ge=0, le=1_000_000)
    reorder_point: float | None = Field(default=None, ge=0, le=1_000_000)


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:24] or "item"


def _new_id(prefix: str, name: str, taken: set[str]) -> str:
    base = f"{prefix}-{_slug(name)}"
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    return out


def _jsonable(d: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in d.items()}


async def _load(
    db: Session, bank: BankClient, jinius: JiniusClient
) -> tuple[service.Inputs, dict[str, Any]]:
    inputs = await _inputs(db, bank, jinius)
    return inputs, inv_state.read(db, inputs.today)


def _find(items: list[dict], item_id: str, what: str) -> dict:
    for it in items:
        if it["id"] == item_id:
            return it
    raise HTTPException(status_code=404, detail=f"No such {what}")


@router.post("/assets", status_code=201)
async def add_asset(body: AssetIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    inputs, data = await _load(db, bank, jinius)
    if body.purchase_date > inputs.today:
        raise HTTPException(status_code=422, detail="The purchase date can't be in the future")
    item = _jsonable(body.model_dump())
    item["name_el"] = _clean(body.name_el) or body.name
    item["category"] = body.category or body.kind
    item["id"] = _new_id("asset", body.name, {a["id"] for a in data["assets"]})
    item.update({"quality": {}, "rating": 4.0, "service_history": []})
    if item.get("issue") and not item.get("issue_el"):
        item["issue_el"] = item["issue"]
    data["assets"].append(item)
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.asset.added", entity_type="inventory_asset",
        entity_id=item["id"], summary=f"Added equipment: {item['name']}",
        summary_el=f"Νέος εξοπλισμός: {item['name_el']}",
        details={"purchase_price_cents": item["purchase_price_cents"]},
    )  # fmt: skip
    db.commit()
    return engine.asset_out(item, inputs.today)


@router.put("/assets/{asset_id}")
async def edit_asset(
    asset_id: str, body: AssetPatch, db: DbDep, bank: BankDep, jinius: JiniusDep
) -> dict:
    inputs, data = await _load(db, bank, jinius)
    item = _find(data["assets"], asset_id, "equipment")
    changes = _jsonable(body.model_dump(exclude_unset=True))
    if "name" in changes and changes["name"] is None:
        raise HTTPException(status_code=422, detail="Name the item")
    if changes.get("purchase_date") and date.fromisoformat(changes["purchase_date"]) > inputs.today:
        raise HTTPException(status_code=422, detail="The purchase date can't be in the future")
    if "name" in changes and "name_el" not in changes:
        changes["name_el"] = changes["name"]
    if "next_service" in changes and item.get("service_bill_id"):
        item.pop("service_bill_id")  # the owner rebooked it: no longer the scenario's bill
    item.update(changes)
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.asset.updated", entity_type="inventory_asset",
        entity_id=asset_id, summary=f"Updated equipment: {item['name']}",
        summary_el=f"Ενημέρωση εξοπλισμού: {item['name_el']}", details={"changed": sorted(changes)},
    )  # fmt: skip
    db.commit()
    return engine.asset_out(item, inputs.today)


@router.delete("/assets/{asset_id}")
async def remove_asset(asset_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    inputs, data = await _load(db, bank, jinius)
    item = _find(data["assets"], asset_id, "equipment")
    data["assets"] = [a for a in data["assets"] if a["id"] != asset_id]
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.asset.removed", entity_type="inventory_asset",
        entity_id=asset_id, summary=f"Removed equipment: {item['name']}",
        summary_el=f"Αφαιρέθηκε εξοπλισμός: {item['name_el']}",
    )  # fmt: skip
    db.commit()
    return {"removed": asset_id}


@router.post("/stock", status_code=201)
async def add_stock(body: StockIn, db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    inputs, data = await _load(db, bank, jinius)
    item = _jsonable(body.model_dump(exclude={"usage_per_day"}))
    item["name_el"] = _clean(body.name_el) or body.name
    item["unit_el"] = _clean(body.unit_el) or body.unit
    item["category"] = body.category or _slug(body.name).replace("-", "_")[:24]
    item["id"] = _new_id("stock", body.name, {s["id"] for s in data["stock"]})
    if body.reorder_point is None:
        item.pop("reorder_point")
    if body.usage_per_day is not None:
        item["usage"] = {"per_day": body.usage_per_day}
    elif body.supplier:
        item["usage"] = {"supplier": body.supplier, "share": 1.0}
    else:
        item["usage"] = {}
    item["delivery_keywords"] = [item["category"].replace("_", " ")]
    data["stock"].append(item)
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.stock.added", entity_type="inventory_stock",
        entity_id=item["id"], summary=f"Added stock: {item['name']}",
        summary_el=f"Νέο απόθεμα: {item['name_el']}", details={"level": item["level"]},
    )  # fmt: skip
    db.commit()
    return engine.stock_out(item, inputs.history, inputs.bills, inputs.today)


@router.put("/stock/{stock_id}")
async def edit_stock(
    stock_id: str, body: StockPatch, db: DbDep, bank: BankDep, jinius: JiniusDep
) -> dict:
    inputs, data = await _load(db, bank, jinius)
    item = _find(data["stock"], stock_id, "stock item")
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is None:
        raise HTTPException(status_code=422, detail="Name the item")
    if "usage_per_day" in changes:
        v = changes.pop("usage_per_day")
        item["usage"] = {"per_day": v} if v is not None else item.get("usage", {})
    if "reorder_point" in changes and changes["reorder_point"] is None:
        changes.pop("reorder_point")
        item.pop("reorder_point", None)
    if "name" in changes and "name_el" not in changes:
        changes["name_el"] = changes["name"]
    item.update(changes)
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.stock.updated", entity_type="inventory_stock",
        entity_id=stock_id, summary=f"Updated stock: {item['name']}",
        summary_el=f"Ενημέρωση αποθέματος: {item['name_el']}",
        details={"changed": sorted(body.model_dump(exclude_unset=True))},
    )  # fmt: skip
    db.commit()
    return engine.stock_out(item, inputs.history, inputs.bills, inputs.today)


@router.delete("/stock/{stock_id}")
async def remove_stock(stock_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep) -> dict:
    inputs, data = await _load(db, bank, jinius)
    item = _find(data["stock"], stock_id, "stock item")
    data["stock"] = [s for s in data["stock"] if s["id"] != stock_id]
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.stock.removed", entity_type="inventory_stock",
        entity_id=stock_id, summary=f"Removed stock: {item['name']}",
        summary_el=f"Αφαιρέθηκε απόθεμα: {item['name_el']}",
    )  # fmt: skip
    db.commit()
    return {"removed": stock_id}


# ---- Act on a need ------------------------------------------------------------------------------
async def _need(
    db: Session, bank: BankClient, jinius: JiniusClient, provider: OffersProvider, need_id: str
) -> tuple[service.Inputs, dict[str, Any], dict[str, Any]]:
    inputs, data = await _load(db, bank, jinius)
    out = _build_needs(db, inputs, provider, data)
    need = next((n for n in out["needs"] if n["id"] == need_id), None)
    if need is None:
        raise HTTPException(status_code=404, detail="No such need")
    return inputs, data, need


def _option(need: dict[str, Any], kind: str) -> dict[str, Any] | None:
    return next((o for o in need["options"] if o["kind"] == kind), None)


def _mark(data: dict[str, Any], need_id: str, **fields: Any) -> None:
    data.setdefault("actions", {})[need_id] = {
        **(data["actions"].get(need_id) or {}),
        **fields,
        "at": datetime.now(UTC).isoformat(),
    }


class PayIn(BaseModel):
    on: date | None = Field(default=None, alias="date")


@router.post("/needs/{need_id}/pay")
async def pay_from_cash(
    need_id: str,
    db: DbDep,
    bank: BankDep,
    jinius: JiniusDep,
    provider: OffersDep,
    body: PayIn | None = None,
) -> dict:
    """The owner's tap on "Pay from cash": the payment goes into the plan on the day the Payments
    agent picked (or the day chosen), only if the balance stays above the safety buffer."""
    inputs, data, need = await _need(db, bank, jinius, provider, need_id)
    opt = _option(need, "cash")
    if need["status"] != "open":
        raise HTTPException(status_code=409, detail=f"Already {need['status']}")
    if opt is None or need["in_forecast"]:
        raise HTTPException(status_code=409, detail="Nothing to pay from cash here")
    on = (body.on if body and body.on else None) or date.fromisoformat(opt["date"])
    rows = service.active_adjustments(db)
    fc = service.run(inputs, service.adjustments_from_rows(inputs, rows))
    balances = [p["balance_cents"] for p in fc.points]
    floor = max(_buffer(db), MIN_FLOOR_CENTS)
    check = engine.cash_check(
        balances, inputs.today, need["cost_cents"], on, (on, on), floor, False
    )
    if not engine.cash_allowed(check["verdict"], need["cost_cents"]):
        raise LocalizedError(
            409,
            f"Paying {eur(need['cost_cents'])} on {day(on)} would take your balance too low. Pick another option.",
            f"Η πληρωμή {eur(need['cost_cents'], 'el')} στις {day(on, 'el')} θα έριχνε το υπόλοιπο πολύ χαμηλά. Διαλέξτε άλλη επιλογή.",
            "below_buffer",
        )
    label = f"{need['title']} ({need['supplier']})" if need.get("supplier") else need["title"]
    adj = PlanAdjustment(
        kind="one_off", on_date=on, amount_cents=-need["cost_cents"], label=label[:200],
        source="agent", note=f"inventory:{need_id}",
    )  # fmt: skip
    db.add(adj)
    db.flush()
    _mark(data, need_id, status="paid", date=on.isoformat(), adjustment_id=adj.id)
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.pay_cash", entity_type="inventory_need", entity_id=need_id,
        summary=f"Pay from cash: {need['title']}, {eur(need['cost_cents'])} on {day(on)}",
        summary_el=f"Πληρωμή με μετρητά: {need['title_el']}, {eur(need['cost_cents'], 'el')} στις {day(on, 'el')}",
        details={"amount_cents": need["cost_cents"], "date": on.isoformat(), "proposed_by": "agent:payments",
                 "worst_cents": check["worst_cents"], "floor_cents": floor, "adjustment_id": adj.id},
    )  # fmt: skip
    db.commit()
    return {
        "status": "paid",
        "message": f"In your plan: {eur(need['cost_cents'])} on {day(on)}, timed by the Payments agent.",
        "message_el": f"Μπήκε στο πλάνο: {eur(need['cost_cents'], 'el')} στις {day(on, 'el')}, στη μέρα που διάλεξε ο πράκτορας πληρωμών.",
    }


@router.post("/needs/{need_id}/claim")
async def claim_warranty(
    need_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep, provider: OffersDep
) -> dict:
    inputs, data, need = await _need(db, bank, jinius, provider, need_id)
    if need["kind"] != "warranty":
        raise HTTPException(status_code=409, detail="Not a warranty repair")
    if need["status"] != "open":
        raise HTTPException(status_code=409, detail=f"Already {need['status']}")
    _mark(data, need_id, status="claimed")
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.warranty_claim", entity_type="inventory_need", entity_id=need_id,
        summary=f"Warranty claim: {need['item_name']}", summary_el=f"Αίτημα εγγύησης: {need['item_name_el']}",
        details={"until": need["date"]},
    )  # fmt: skip
    db.commit()
    return {
        "status": "claimed",
        "message": f"Warranty claim logged for the {need['item_name'].lower()}. Nothing to pay.",
        "message_el": f"Το αίτημα εγγύησης για {need['item_name_el'].lower()} καταγράφηκε. Δεν πληρώνετε τίποτα.",
    }


class OrderIn(BaseModel):
    listing_id: str = Field(pattern=r"^[\w-]{1,64}$")


@router.post("/needs/{need_id}/order")
async def order_on_jinius(
    need_id: str, body: OrderIn, db: DbDep, bank: BankDep, jinius: JiniusDep, provider: OffersDep
) -> dict:
    """An order request to the Jinius Marketplace seller (a mock until the API is shared). Not a
    payment: the forecast doesn't change until the owner pays (cash or the loan)."""
    inputs, data, need = await _need(db, bank, jinius, provider, need_id)
    opt = _option(need, "jinius_buy")
    if opt is None:
        raise HTTPException(status_code=409, detail="Nothing to buy on Jinius here")
    if need["status"] != "open":
        raise HTTPException(status_code=409, detail=f"Already {need['status']}")
    listing = next((x for x in opt["listings"] if x["id"] == body.listing_id), None)
    if listing is None:
        raise HTTPException(status_code=404, detail="No such listing")
    _mark(
        data,
        need_id,
        status="ordered",
        listing_id=listing["id"],
        price_cents=listing["price_cents"],
    )
    inv_state.save(db, data)
    audit.record(
        db, actor="user", action="inventory.jinius_order", entity_type="inventory_need", entity_id=need_id,
        summary=f"Order request on the Jinius Marketplace: {listing['product']} from {listing['supplier']}, {eur(listing['price_cents'])}",
        summary_el=f"Αίτημα παραγγελίας στο Jinius Marketplace: {listing['product_el']} από {listing['supplier']}, {eur(listing['price_cents'], 'el')}",
        details={"listing_id": listing["id"], "price_cents": listing["price_cents"], "mock": True},
    )  # fmt: skip
    db.commit()
    return {
        "status": "ordered",
        "message": f"Order request sent to {listing['supplier']} on the Jinius Marketplace. Nothing is paid yet.",
        "message_el": f"Το αίτημα παραγγελίας στάλθηκε στην {listing['supplier']} μέσω Jinius Marketplace. Δεν έγινε καμία πληρωμή.",
    }


@router.post("/needs/{need_id}/tender")
async def tender_on_jinius(
    need_id: str, db: DbDep, bank: BankDep, jinius: JiniusDep, provider: OffersDep
) -> dict:
    """Ask same-quality Marketplace suppliers for a quote through Jinius Tenders (when there is no
    cost-cut switch for it). The tender shows on the Jinius page like the others."""
    inputs, data, need = await _need(db, bank, jinius, provider, need_id)
    opt = _option(need, "jinius_tender")
    if opt is None or opt.get("path") != f"/inventory/needs/{need_id}/tender":
        raise HTTPException(
            status_code=409, detail="Request quotes from the cost-cut switch instead"
        )
    if opt.get("requested"):
        raise HTTPException(status_code=409, detail="Quotes already requested")
    raw = next(
        n
        for n in engine.detect_needs(
            *_rows(data, inputs),
            inputs.bills,
            inputs.today,
            {o.id: o for o in provider.catalogue()},
        )
        if n["id"] == need_id
    )
    cat = raw["category"]
    current = _current_for(cat)
    invitees = engine.tender_listings(cat, current, _business_offers(provider))
    stock = next((s for s in _rows(data, inputs)[1] if s["id"] == need["item_id"]), None)
    units = (
        int(round(stock["usage_per_day"] * 365))
        if stock
        else max(1, int(need.get("quantity") or 1))
    )
    unit = invitees[0].unit if invitees else (need.get("unit") or "unit")
    unit_el = invitees[0].unit_el if invitees else (need.get("unit_el") or "μονάδα")
    label = need["title"].removeprefix("Reorder ")
    label_el = need["title_el"].removeprefix("Νέα παραγγελία: ")
    request = TenderRequest(
        reference=need_id, category=cat,
        title=f"{label[:1].upper()}{label[1:]}, {units:,} a year ({unit})",
        title_el=f"{label_el[:1].upper()}{label_el[1:]}, {f'{units:,}'.replace(',', '.')} τον χρόνο ({unit_el})",
        quantity=units, unit=unit, unit_el=unit_el,
        invitees=[TenderInvitee(offer_id=o.id, supplier=o.supplier, listing=o.model_dump()) for o in invitees],
    )  # fmt: skip
    try:
        tender = await jinius.create_tender(request)
    except JiniusUnavailable as e:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(e)) from e
    st = jinius_local.read(db)
    st["tenders"][tender.tender_id] = {
        "saving_id": need_id,
        "current": current.model_dump() if current else None,
        "units_per_year": units,
        "label": label,
        "label_el": label_el,
    }
    jinius_local.save(db, st)
    _mark(data, need_id, tender_id=tender.tender_id)
    inv_state.save(db, data)
    names = [i.supplier for i in tender.invitees]
    audit.record(
        db, actor="user", action="inventory.tender", entity_type="jinius_tender", entity_id=tender.tender_id,
        summary=f"Jinius tender {tender.tender_id} for {label}: asked {', '.join(names)}",
        summary_el=f"Διαγωνισμός Jinius {tender.tender_id} για {label_el}: ζητήθηκε προσφορά από {', '.join(names)}",
        details={"need_id": need_id, "invitees": names, "mock": True},
    )  # fmt: skip
    db.commit()
    return {
        "status": "quote_requested",
        "tender_id": tender.tender_id,
        "message": f"Quote request sent to {', '.join(names)} through Jinius Tenders.",
        "message_el": f"Το αίτημα προσφοράς στάλθηκε σε {', '.join(names)} μέσω Jinius Tenders.",
    }
