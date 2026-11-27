# ruff: noqa: E501  (bilingual prose templates)
"""Inventory engine: pure functions over the inventory, the account history, the bills and the
live forecast. No database, no I/O.

Upcoming needs, each with a date, a cost and a cash check against the 90-day forecast:
- a service due in the next 90 days (already booked when a supplier bill matches it);
- equipment near the end of its life that is worn or costs more to keep (the deck oven);
- a free fix: a fault on equipment still under warranty;
- stock that runs out before the next booked delivery (with a safety margin).

Options, in this order (docs/smart-loans-and-partner-apis.md):
1. Free fixes first: a warranty claim; the cheaper same-quality supplier via Jinius Tenders.
2. Pay from cash when the balance stays above the safety buffer (moving the date a little if that
   is what keeps it there, as the Payments agent does).
3. Only when no date keeps the buffer, and the amount is worth a loan, a Bank of Cyprus loan:
   the equipment loan for equipment (the growth plan's own terms for the oven), the
   working-capital loan otherwise. Never a loan when cash covers it with the buffer intact.
4. Buying through Jinius: Marketplace listings for replacements (same quality or an upgrade, never
   worse), Jinius Tenders quotes for services and stock.
"""

from __future__ import annotations

import statistics
from datetime import date, timedelta
from typing import Any, Literal

from app.agents.financing import APR as WC_APR
from app.agents.financing import TERM_MONTHS as WC_TERM
from app.agents.text import day, eur
from app.growth.plan import (
    EQUIPMENT_APR,
    EQUIPMENT_TERM,
    OVEN_LIVE_DAY,
    OVEN_PRICE_CENTS,
    first_of_next_month,
)
from app.integrations.bank.base import Transaction
from app.integrations.jinius.base import Bill
from app.integrations.offers.base import Offer
from app.offers import engine as offers
from app.routers.afford import judge, with_purchase
from app.routers.financing import monthly_payment, schedule

Verdict = Literal["yes", "tight", "gap", "no", "unknown"]

HISTORY_DAYS = 182
SERVICE_HORIZON_DAYS = 90
EOL_HORIZON_DAYS = 365
RISING_SERVICE_PCT = 15.0  # service costs up this much over the history: a replacement candidate
LOAN_MIN_CENTS = 100_000  # below €1,000 a loan isn't worth the paperwork
SERVICE_EARLIER_DAYS = 30  # a service can be booked up to a month earlier
REPLACE_LATER_DAYS = 45  # a replacement can wait up to six weeks
CONDITIONS = ("new", "good", "fair", "worn", "poor")
RANK = {"unknown": -1, "no": 0, "gap": 1, "tight": 2, "yes": 3}


def _d(v: Any) -> date | None:
    if v is None or v == "":
        return None
    return v if isinstance(v, date) else date.fromisoformat(str(v))


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


# ---- Equipment ----------------------------------------------------------------------------------
def service_trend_pct(asset: dict[str, Any]) -> float | None:
    """How much dearer the latest service was than the first one on record (None under 2 visits)."""
    hist = [h for h in asset.get("service_history") or [] if h.get("cost_cents")]
    if len(hist) < 2:
        return None
    first, last = hist[0]["cost_cents"], hist[-1]["cost_cents"]
    return round((last - first) / first * 100, 1) if first else None


def asset_out(asset: dict[str, Any], today: date) -> dict[str, Any]:
    bought = _d(asset["purchase_date"])
    assert bought is not None
    eol = add_years(bought, int(asset["expected_life_years"]))
    age = (today - bought).days / 365.25
    warranty = _d(asset.get("warranty_until"))
    life = max(1, int(asset["expected_life_years"]))
    used = min(1.0, max(0.0, age / life))
    # Straight-line book value: what the books would still carry (0 at the end of its life).
    book = round(int(asset["purchase_price_cents"]) * (1 - used))
    trend = service_trend_pct(asset)
    yearly_service = 0
    if asset.get("service_interval_months"):
        yearly_service = (
            int(asset.get("service_cost_cents") or 0) * 12 // int(asset["service_interval_months"])
        )
    return asset | {
        "age_years": round(age, 1),
        "end_of_life": eol.isoformat(),
        "years_left": round((eol - today).days / 365.25, 1),
        "life_used_pct": round(used * 100),
        "book_value_cents": book,
        "warranty_active": bool(warranty and warranty >= today),
        "service_trend_pct": trend,
        "service_year_cents": yearly_service,
        "energy_kwh_year": round(asset["energy_kwh_day"] * 365)
        if asset.get("energy_kwh_day")
        else None,
    }


# ---- Stock --------------------------------------------------------------------------------------
def _supplier_payments(history: list[Transaction], supplier: str, today: date) -> list[Transaction]:
    start = today - timedelta(days=HISTORY_DAYS)
    name = supplier.lower()
    return [
        t
        for t in history
        if t.amount_cents < 0 and name in t.description.lower() and start <= t.posting_date < today
    ]


def usage_per_day(
    item: dict[str, Any], history: list[Transaction], today: date
) -> tuple[float, str, str]:
    """Units used a day, read from the purchase history, and how (EN, EL)."""
    usage = item.get("usage") or {}
    price = max(1, int(item["unit_price_cents"]))
    if usage.get("supplier"):
        pays = _supplier_payments(history, usage["supplier"], today)
        if pays:
            spent = -sum(t.amount_cents for t in pays) * float(usage.get("share", 1.0))
            first = min(t.posting_date for t in pays)
            days = max(28, (today - first).days)
            per_day = spent / price / days
            share = float(usage.get("share", 1.0))
            share_en = "" if share >= 0.999 else f" ({round(share * 100)}% of it)"
            share_el = "" if share >= 0.999 else f" (το {round(share * 100)}%)"
            return (
                per_day,
                f"From {len(pays)} payments to {usage['supplier']} in the last {days} days{share_en}, at {eur(price)}/{item['unit']}.",
                f"Από {len(pays)} πληρωμές προς {usage['supplier']} τις τελευταίες {days} ημέρες{share_el}, προς {eur(price, 'el')}/{item['unit_el']}.",
            )
    if usage.get("units_per_year"):
        n = int(usage["units_per_year"])
        return (
            n / 365,
            f"{n:,} a year, bought in the quarterly bulk order.",
            f"{n:,} τον χρόνο, από την τριμηνιαία μεγάλη παραγγελία.".replace(",", "."),
        )
    if usage.get("per_day"):
        v = float(usage["per_day"])
        return v, "Entered by you.", "Από εσάς."
    return 0.0, "No usage on record yet.", "Δεν υπάρχει ακόμα κατανάλωση."


def next_delivery(
    item: dict[str, Any], bills: list[Bill], history: list[Transaction], today: date
) -> tuple[date | None, str | None]:
    """The next booked delivery: a supplier bill that mentions the item, or else the supplier's
    regular rhythm on the statement (last payment + the usual gap)."""
    words = [w.lower() for w in item.get("delivery_keywords") or [item.get("category", "")] if w]
    supplier = str(item.get("supplier", "")).lower()
    booked = sorted(
        (b for b in bills if b.due_date >= today and supplier and supplier in b.supplier_name.lower()
         and any(w in b.description.lower() for w in words)),
        key=lambda b: b.due_date,
    )  # fmt: skip
    if booked:
        return booked[0].due_date, booked[0].bill_id
    usage = item.get("usage") or {}
    if usage.get("supplier"):
        pays = sorted(t.posting_date for t in _supplier_payments(history, usage["supplier"], today))
        if len(pays) >= 3:
            gap = int(statistics.median((b - a).days for a, b in zip(pays, pays[1:], strict=False)))
            if gap > 0:
                nxt = pays[-1] + timedelta(days=gap)
                while nxt < today:
                    nxt += timedelta(days=gap)
                return nxt, None
    return None, None


def stock_out(
    item: dict[str, Any], history: list[Transaction], bills: list[Bill], today: date
) -> dict[str, Any]:
    per_day, basis, basis_el = usage_per_day(item, history, today)
    level = float(item["level"])
    cover = level / per_day if per_day > 0 else None
    lead, safety = int(item.get("lead_days", 2)), int(item.get("safety_days", 2))
    reorder_point = item.get("reorder_point")
    if reorder_point is None:
        reorder_point = round(per_day * (lead + safety))
    delivery, bill_id = next_delivery(item, bills, history, today)
    run_out = today + timedelta(days=int(cover)) if cover is not None else None
    # Short: it runs out before the next delivery arrives (keeping the safety days in hand).
    short = bool(
        cover is not None and (delivery is None or cover < (delivery - today).days + safety)
    )
    below = level <= float(reorder_point)
    status = "reorder" if short else ("low" if below else "ok")
    return item | {
        "usage_per_day": round(per_day, 2),
        "usage_week": round(per_day * 7, 1),
        "usage_basis": basis,
        "usage_basis_el": basis_el,
        "days_cover": round(cover, 1) if cover is not None else None,
        "run_out_date": run_out.isoformat() if run_out else None,
        "reorder_point": reorder_point,
        "below_reorder_point": below,
        "next_delivery": delivery.isoformat() if delivery else None,
        "next_delivery_bill_id": bill_id,
        "value_cents": round(level * int(item["unit_price_cents"])),
        "status": status,
    }


# ---- Needs --------------------------------------------------------------------------------------
def growth_oven_date(today: date) -> date:
    """When the growth plan's oven arrives (and its equipment loan pays out)."""
    return first_of_next_month(today).replace(day=OVEN_LIVE_DAY)


def _replacement_cost(asset: dict[str, Any], catalogue: dict[str, Offer]) -> int:
    if asset.get("kind") == "oven":
        return OVEN_PRICE_CENTS  # the growth plan's oven, so both pages tell one story
    offer = catalogue.get(asset.get("replacement_offer_id") or "")
    if offer:
        return offer.unit_price_cents
    return int(asset.get("replacement_cost_cents") or asset["purchase_price_cents"])


def _short(name: str) -> str:
    """ "Deck oven, 3 decks" -> "deck oven" (for sentences)."""
    return name.split(",")[0].strip().lower()


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _replace_plain(
    a: dict[str, Any], short: str, price: int, yearly: int, payback: int | None, lang: str
) -> str:
    years = int(a.get("age_years") or 0)
    if lang == "el":
        out = f"{_cap(short)}: {years} ετών"
        out += (
            f", η συντήρηση κοστίζει {eur(yearly, 'el')} τον χρόνο."
            if yearly
            else ", κοντά στο τέλος της ζωής του."
        )
        out += f" Ένας καινούργιος κοστίζει {eur(price, 'el')}"
        out += f" και αποσβένεται σε {payback} μήνες." if payback else "."
        return out
    out = f"Your {short} is {years} years old"
    out += (
        f" and its servicing costs {eur(yearly)} a year."
        if yearly
        else " and near the end of its life."
    )
    out += f" A new one costs {eur(price)}"
    out += f" and pays for itself in {payback} months." if payback else "."
    return out


def detect_needs(
    assets: list[dict[str, Any]],
    stock: list[dict[str, Any]],
    bills: list[Bill],
    today: date,
    catalogue: dict[str, Offer],
    oven_payback_months: int | None = None,
) -> list[dict[str, Any]]:
    """Every upcoming need, soonest first. `assets` and `stock` are the *_out() rows. Each has a
    `plain` sentence for owners who aren't finance people, and `why` with the details."""
    bills_by_id = {b.bill_id: b for b in bills}
    needs: list[dict[str, Any]] = []
    for a in assets:
        name, name_el = a["name"], a["name_el"]
        short, short_el = _short(name), _short(name_el)
        # Free fix: a fault while the warranty still runs.
        if (
            a.get("issue")
            and a.get("warranty_active")
            and a.get("condition") in ("fair", "worn", "poor")
        ):
            until = _d(a["warranty_until"])
            assert until is not None
            needs.append({
                "id": f"fix-{a['id']}", "kind": "warranty", "item_type": "asset", "item_id": a["id"],
                "title": f"{name}: claim the repair under warranty",
                "title_el": f"{name_el}: επισκευή με την εγγύηση",
                "why": f"{a['issue']} The warranty runs until {day(until)}, so the repair costs nothing if you claim it before then.",
                "why_el": f"{a['issue_el']} Η εγγύηση ισχύει μέχρι τις {day(until, 'el')}, άρα η επισκευή δεν κοστίζει τίποτα αν τη ζητήσετε πριν.",
                "plain": f"{a['issue']} The warranty pays for the repair until {day(until)}.",
                "plain_el": f"{a['issue_el']} Η εγγύηση πληρώνει την επισκευή μέχρι τις {day(until, 'el')}.",
                "date": until, "cost_cents": 0, "in_forecast": False, "bill_id": None,
                "category": None, "loan_kind": None, "prefer": until, "window": (today, until),
            })  # fmt: skip
        # Service due in the next 90 days.
        nxt = _d(a.get("next_service"))
        cost = int(a.get("service_cost_cents") or 0)
        if nxt and cost and nxt <= today + timedelta(days=SERVICE_HORIZON_DAYS):
            bill = bills_by_id.get(a.get("service_bill_id") or "")
            booked = bill is not None and bill.due_date >= today
            when = bill.due_date if booked and bill else max(nxt, today)
            amount = bill.amount_cents if booked and bill else cost
            provider = a.get("service_provider") or ""
            trend = a.get("service_trend_pct")
            trend_en = (
                f" Each visit costs {trend:g}% more than two years ago."
                if trend and trend >= RISING_SERVICE_PCT
                else ""
            )
            trend_el = (
                f" Κάθε επίσκεψη κοστίζει {str(trend).replace('.', ',')}% περισσότερο από πριν από δύο χρόνια."
                if trend and trend >= RISING_SERVICE_PCT
                else ""
            )
            booked_en = (
                f" Already booked: {provider}'s bill {bill.bill_id} is in your forecast."
                if booked and bill
                else ""
            )
            booked_el = (
                f" Έχει ήδη κλειστεί: ο λογαριασμός {bill.bill_id} της {provider} είναι στην πρόβλεψή σας."
                if booked and bill
                else ""
            )
            needs.append({
                "id": f"svc-{a['id']}", "kind": "service", "item_type": "asset", "item_id": a["id"],
                "title": f"{name}: service due",
                "title_el": f"{name_el}: συντήρηση",
                "why": f"Service by {provider}, {eur(amount)}, due {day(when)}.{booked_en}{trend_en}",
                "why_el": f"Συντήρηση από {provider}, {eur(amount, 'el')}, στις {day(when, 'el')}.{booked_el}{trend_el}",
                "plain": f"Your {short} needs its service on {day(when)}: {eur(amount)}." + (" It's already booked and in your plan." if booked else ""),
                "plain_el": f"{_cap(short_el)}: συντήρηση στις {day(when, 'el')}, {eur(amount, 'el')}." + (" Είναι ήδη κλεισμένη και στο πλάνο σας." if booked else ""),
                "date": when, "cost_cents": amount, "in_forecast": booked, "bill_id": bill.bill_id if booked and bill else None,
                "category": "oven_service" if a.get("kind") == "oven" else None,
                "loan_kind": "working_capital", "prefer": when,
                "window": (max(today + timedelta(days=1), when - timedelta(days=SERVICE_EARLIER_DAYS)), when),
                "provider": provider,
            })  # fmt: skip
        # End of life: within a year and worn, poor or getting dearer to keep.
        eol = _d(a["end_of_life"])
        assert eol is not None
        trend = a.get("service_trend_pct") or 0
        ageing = a.get("condition") in ("worn", "poor") or trend >= RISING_SERVICE_PCT
        if (eol <= today + timedelta(days=EOL_HORIZON_DAYS) and ageing) or a.get(
            "condition"
        ) == "poor":
            price = _replacement_cost(a, catalogue)
            when = (
                growth_oven_date(today)
                if a.get("kind") == "oven"
                else max(today + timedelta(days=14), min(eol, today + timedelta(days=60)))
            )
            yearly = int(a.get("service_year_cents") or 0)
            capacity = a.get("kind") == "oven"
            extra_en = (
                " It's full on Fridays, Saturdays and in December, so a bigger oven sells more on your busiest days."
                if capacity
                else ""
            )
            extra_el = (
                " Γεμίζει Παρασκευή, Σάββατο και τον Δεκέμβριο, άρα ένας μεγαλύτερος φούρνος πουλά περισσότερο τις πιο φορτωμένες μέρες."
                if capacity
                else ""
            )
            svc_en = (
                f" Servicing costs {eur(yearly)} a year and rose {trend:g}% in two years."
                if yearly and trend
                else ""
            )
            svc_el = (
                f" Η συντήρηση κοστίζει {eur(yearly, 'el')} τον χρόνο και ανέβηκε {str(trend).replace('.', ',')}% σε δύο χρόνια."
                if yearly and trend
                else ""
            )
            needs.append({
                "id": f"eol-{a['id']}", "kind": "replace", "item_type": "asset", "item_id": a["id"],
                "title": f"{name}: plan the replacement",
                "title_el": f"{name_el}: σχέδιο αντικατάστασης",
                "why": f"Bought in {a['purchase_date'][:4]}, it reaches the end of its {a['expected_life_years']}-year life on {day(eol)} {eol.year}.{svc_en}{extra_en}",
                "why_el": f"Αγοράστηκε το {a['purchase_date'][:4]} και φτάνει στο τέλος της ζωής του ({a['expected_life_years']} χρόνια) στις {day(eol, 'el')} {eol.year}.{svc_el}{extra_el}",
                "plain": _replace_plain(a, short, price, yearly, oven_payback_months, "en"),
                "plain_el": _replace_plain(a, short_el, price, yearly, oven_payback_months, "el"),
                "date": when, "cost_cents": price, "in_forecast": False, "bill_id": None,
                "category": a.get("category"), "loan_kind": "equipment", "prefer": when,
                "window": (when, when + timedelta(days=REPLACE_LATER_DAYS)),
            })  # fmt: skip
    for s in stock:
        if s.get("status") != "reorder" or not s.get("usage_per_day"):
            continue
        per_day = float(s["usage_per_day"])
        cover = float(s["days_cover"] or 0)
        lead, safety = int(s.get("lead_days", 2)), int(s.get("safety_days", 2))
        delivery = _d(s.get("next_delivery"))
        until = (delivery - today).days if delivery else 30
        need_units = per_day * (until - cover + safety + lead)
        step = 10 if per_day >= 1 else 1
        qty = max(step, int(-(-need_units // step) * step))
        order_by = max(
            today + timedelta(days=1), today + timedelta(days=int(cover) - lead - safety)
        )
        cost = qty * int(s["unit_price_cents"])
        run_out = _d(s.get("run_out_date"))
        nd_en = f"the next delivery ({day(delivery)})" if delivery else "any booked delivery"
        nd_el = (
            f"την επόμενη παράδοση ({day(delivery, 'el')})"
            if delivery
            else "οποιαδήποτε κλεισμένη παράδοση"
        )
        needs.append({
            "id": f"stock-{s['id'].removeprefix('stock-')}", "kind": "reorder", "item_type": "stock", "item_id": s["id"],
            "title": f"Reorder {s['name'].split(',')[0].lower()}",
            "title_el": f"Νέα παραγγελία: {s['name_el'].split(',')[0].lower()}",
            "why": f"{s['level']:g} {s['unit']}s left, about {cover:g} days at {per_day:g} a day: it runs out around {day(run_out) if run_out else '?'}, before {nd_en}. Order {qty} by {day(order_by)}.",
            "why_el": f"Έμειναν {str(s['level']).replace('.', ',')} ({s['unit_el']}), περίπου {str(cover).replace('.', ',')} ημέρες με {str(per_day).replace('.', ',')} την ημέρα: τελειώνει γύρω στις {day(run_out, 'el') if run_out else '?'}, πριν από {nd_el}. Παραγγείλετε {qty} μέχρι τις {day(order_by, 'el')}.",
            "plain": f"You have {_short(s['name'])} for about {round(cover)} days, but the next delivery is "
                     + (f"on {day(delivery)}" if delivery else "not booked")
                     + f". Order {qty} {s['unit']}s by {day(order_by)}: {eur(cost)}.",
            "plain_el": f"{_cap(_short(s['name_el']))}: φτάνει για περίπου {round(cover)} ημέρες, αλλά η επόμενη παράδοση "
                        + (f"είναι στις {day(delivery, 'el')}" if delivery else "δεν έχει κλειστεί")
                        + f". Παραγγείλετε {qty} ({s['unit_el']}) μέχρι τις {day(order_by, 'el')}: {eur(cost, 'el')}.",
            "date": order_by, "cost_cents": cost, "in_forecast": False, "bill_id": None,
            "category": s.get("category"), "loan_kind": "working_capital", "prefer": order_by,
            "window": (today + timedelta(days=1), order_by),
            "quantity": qty, "unit": s["unit"], "unit_el": s["unit_el"], "supplier": s.get("supplier"),
        })  # fmt: skip
    needs.sort(key=lambda n: (n["date"], n["id"]))
    return needs


# ---- Cash check ---------------------------------------------------------------------------------
def cash_check(
    balances: list[int],
    today: date,
    amount: int,
    prefer: date,
    window: tuple[date, date],
    floor: int,
    in_forecast: bool,
) -> dict[str, Any]:
    """Can the account pay `amount` on `prefer` (or another day in `window`) and keep the buffer?

    - yes: the balance stays at or above the floor from that day on;
    - tight: it stays at or above zero but dips below the floor;
    - no: this payment itself takes the balance below zero;
    - gap: the forecast already goes below zero after that day, before this payment (the
      February squeeze): that comes first, and this would only add to it.
    A payment already in the forecast is judged as it is (nothing is added)."""
    end = today + timedelta(days=len(balances) - 1)
    if in_forecast:
        idx = (prefer - today).days
        if not 0 <= idx < len(balances):
            return {
                "verdict": "unknown",
                "date": prefer.isoformat(),
                "moved": False,
                "worst_cents": None,
                "worst_date": None,
            }
        v, worst, wi = judge(balances, idx, floor)
        return {"verdict": v, "date": prefer.isoformat(), "moved": False, "worst_cents": worst,
                "worst_date": (today + timedelta(days=wi)).isoformat()}  # fmt: skip
    lo, hi = max(window[0], today), min(window[1], end)
    if prefer > end or lo > hi:
        return {
            "verdict": "unknown",
            "date": prefer.isoformat(),
            "moved": False,
            "worst_cents": None,
            "worst_date": None,
        }
    tried: list[tuple[int, int, date, str, int, int]] = []
    d = lo
    while d <= hi:
        idx = (d - today).days
        base_v, base_worst, base_i = judge(balances, idx, floor)
        if base_worst < 0:
            v, worst, wi = "gap", base_worst, base_i
        else:
            v, worst, wi = judge(with_purchase(balances, today, [(d, amount)]), idx, floor)
        tried.append((RANK[v], -abs((d - prefer).days), d, v, worst, wi))
        d += timedelta(days=1)
    best = max(tried, key=lambda t: (t[0], t[1], t[2]))
    return {
        "verdict": best[3],
        "date": best[2].isoformat(),
        "moved": best[2] != prefer,
        "worst_cents": best[4],
        "worst_date": (today + timedelta(days=best[5])).isoformat(),
    }


def cash_allowed(verdict: str | None, amount: int) -> bool:
    """Pay from cash when the buffer holds; a small amount (not worth a loan) may also dip into the
    buffer as long as the balance stays above zero."""
    return verdict == "yes" or (verdict == "tight" and amount < LOAN_MIN_CENTS)


def cash_words(
    check: dict[str, Any], need: dict[str, Any], floor: int, buffer: int
) -> tuple[str, str]:
    v = check["verdict"]
    when = _d(check["date"])
    assert when is not None
    worst = check.get("worst_cents") or 0
    wd = _d(check.get("worst_date"))
    fl_en = f"your {eur(buffer)} safety buffer" if buffer >= floor else eur(floor)
    fl_el = (
        f"το αποθεματικό ασφαλείας σας ({eur(buffer, 'el')})"
        if buffer >= floor
        else f"τα {eur(floor, 'el')}"
    )
    if v == "unknown":
        return (
            "Beyond the 90 days Pyxis can see, so it isn't checked yet.",
            "Πέρα από τις 90 ημέρες που βλέπει η Pyxis, γι' αυτό δεν ελέγχθηκε ακόμα.",
        )
    if need["in_forecast"]:
        if v == "yes":
            return (
                f"Already in your forecast, and your balance stays above {fl_en} (lowest {eur(worst)} on {day(wd) if wd else '?'}).",
                f"Είναι ήδη στην πρόβλεψή σας και το υπόλοιπο μένει πάνω από {fl_el} (χαμηλότερο {eur(worst, 'el')} στις {day(wd, 'el') if wd else '?'}).",
            )
        return (
            f"Already in your forecast. After it, your balance dips to {eur(worst)} on {day(wd) if wd else '?'}: the plan on your overview deals with that.",
            f"Είναι ήδη στην πρόβλεψή σας. Μετά από αυτό το υπόλοιπο πέφτει στα {eur(worst, 'el')} στις {day(wd, 'el') if wd else '?'}: το πλάνο στην Επισκόπηση το αντιμετωπίζει.",
        )
    moved_en = (
        f" if you pay on {day(when)} instead of {day(need['prefer'])}"
        if check["moved"]
        else f" on {day(when)}"
    )
    moved_el = (
        f" αν πληρώσετε στις {day(when, 'el')} αντί για τις {day(need['prefer'], 'el')}"
        if check["moved"]
        else f" στις {day(when, 'el')}"
    )
    if v == "yes":
        return (
            f"Cash covers it{moved_en}: your balance stays above {fl_en} (lowest {eur(worst)} on {day(wd) if wd else '?'}).",
            f"Τα μετρητά φτάνουν{moved_el}: το υπόλοιπο μένει πάνω από {fl_el} (χαμηλότερο {eur(worst, 'el')} στις {day(wd, 'el') if wd else '?'}).",
        )
    if v == "tight":
        return (
            f"You could pay it{moved_en}, but your balance would drop to {eur(worst)} on {day(wd) if wd else '?'}, below {fl_en}.",
            f"Θα μπορούσατε να πληρώσετε{moved_el}, αλλά το υπόλοιπο θα έπεφτε στα {eur(worst, 'el')} στις {day(wd, 'el') if wd else '?'}, κάτω από {fl_el}.",
        )
    if v == "gap":
        return (
            f"Your forecast already dips to {eur(worst)} on {day(wd) if wd else '?'}, before this {eur(need['cost_cents'])}. Close that first (the plan on your overview: free fixes, then the bridge); paying from cash now would only add to it.",
            f"Η πρόβλεψή σας ήδη πέφτει στα {eur(worst, 'el')} στις {day(wd, 'el') if wd else '?'}, πριν από αυτά τα {eur(need['cost_cents'], 'el')}. Κλείστε πρώτα αυτό (το πλάνο στην Επισκόπηση: δωρεάν λύσεις και μετά η γέφυρα)· μια πληρωμή με μετρητά τώρα απλώς θα το μεγάλωνε.",
        )
    return (
        f"Paying from cash would leave you {eur(-worst)} short on {day(wd) if wd else '?'}.",
        f"Με μετρητά θα σας έλειπαν {eur(-worst, 'el')} στις {day(wd, 'el') if wd else '?'}.",
    )


# ---- Options ------------------------------------------------------------------------------------
def current_offer(asset: dict[str, Any]) -> Offer:
    return Offer(
        id=asset["id"], supplier="", category=asset.get("category") or asset.get("kind") or "",
        product=asset["name"], product_el=asset["name_el"], unit="unit", unit_el="μονάδα",
        unit_price_cents=int(asset["purchase_price_cents"]), quality=asset.get("quality") or {},
        rating=float(asset.get("rating") or 0), workspace="business",
    )  # fmt: skip


def is_upgrade(cur: Offer, cand: Offer) -> bool:
    """Same kind (grade, certifications, rating) and at least as big on every number, bigger on one."""
    if cand.category != cur.category:
        return False
    cq, kq = cur.quality, cand.quality
    if cq.get("grade") and kq.get("grade") != cq.get("grade"):
        return False
    if not set(cq.get("certs") or []) <= set(kq.get("certs") or []):
        return False
    if cand.rating < cur.rating - offers.RATING_SLACK:
        return False
    nums = [k for k in offers.SPECS if k in cq]
    if not nums or any(kq.get(k) is None or kq[k] < cq[k] for k in nums):
        return False
    return any(kq[k] > cq[k] for k in nums)


def replacement_listings(asset: dict[str, Any], pool: list[Offer]) -> list[dict[str, Any]]:
    """Marketplace listings that are the same quality or an upgrade (never worse). The growth
    plan's oven comes first for the oven."""
    cur = current_offer(asset)
    out = []
    for o in pool:
        if o.category != cur.category:
            continue
        sq = offers.same_quality(cur, o)
        up = is_upgrade(cur, o)
        if not (sq["same_quality"] or up):
            continue
        growth = asset.get("kind") == "oven" and o.unit_price_cents == OVEN_PRICE_CENTS
        out.append({
            "id": o.id, "supplier": o.supplier, "supplier_city": o.supplier_city,
            "product": o.product, "product_el": o.product_el,
            "price_cents": o.unit_price_cents, "rating": o.rating, "delivery_days": o.delivery_days,
            "same_quality": sq["same_quality"], "upgrade": up, "growth_plan": growth,
            "reasons": sq["reasons"] if sq["same_quality"] else [r for r in sq["reasons"] if "too different" not in r] + ["Bigger: an upgrade"],
            "reasons_el": sq["reasons_el"] if sq["same_quality"] else [r for r in sq["reasons_el"] if "μεγάλη διαφορά" not in r] + ["Μεγαλύτερος: αναβάθμιση"],
            "marketplace": "jinius",
        })  # fmt: skip
    out.sort(key=lambda x: (not x["growth_plan"], not x["same_quality"], x["price_cents"], x["id"]))
    return out


def tender_listings(category: str, current: Offer | None, pool: list[Offer]) -> list[Offer]:
    """Marketplace suppliers to ask for a quote: same quality as what's bought today, cheapest first."""
    same = [
        o
        for o in pool
        if o.category == category
        and (current is None or offers.same_quality(current, o)["same_quality"])
    ]
    return sorted(same, key=lambda o: (o.unit_price_cents, o.id))[:3]


def loan_option(need: dict[str, Any], today: date) -> dict[str, Any]:
    amount = int(need["cost_cents"])
    equipment = need.get("loan_kind") == "equipment"
    apr, term = (EQUIPMENT_APR, EQUIPMENT_TERM) if equipment else (WC_APR, WC_TERM)
    payout = _d(need["date"]) or today
    rows = schedule(amount, apr, term, payout)
    return {
        "product": "BoC equipment loan" if equipment else "BoC working-capital loan",
        "product_el": "Δάνειο εξοπλισμού Τράπεζας Κύπρου"
        if equipment
        else "Δάνειο κεφαλαίου κίνησης Τράπεζας Κύπρου",
        "amount_cents": amount,
        "apr": apr,
        "term_months": term,
        "monthly_cents": monthly_payment(amount, apr, term),
        "total_interest_cents": sum(r.interest_cents for r in rows),
        "payout_date": payout.isoformat(),
    }
