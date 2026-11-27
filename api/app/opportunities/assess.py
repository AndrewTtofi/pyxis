"""What an opportunity means for the business: capacity, cash effect, verified data and risk.

Pure functions over the forecast inputs, so the owner's card, the consent snapshot sent to Jinius
and the mock auto-assessment all use the same numbers.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from app.agents.text import day, eur
from app.forecast import service
from app.forecast.engine import Forecast
from app.integrations.jinius.base import Invoice, InvoiceStatus, Sale

SNIPPET_POINTS = 13  # one a week over the 90-day horizon
GRADE_FLOORS = (("A", 90), ("B", 75), ("C", 60), ("D", 45))
PENALTY = {"good": 0, "watch": 10, "risk": 25}


def capacity(o: dict[str, Any], spare_hours_week: int) -> dict[str, Any]:
    """Can the kitchen make it? Hours a week the order needs against the free hours."""
    weeks: dict[str, int] = defaultdict(int)
    for d in o["deliveries"]:
        y, w, _ = date.fromisoformat(d["date"]).isocalendar()
        weeks[f"{y}-W{w:02d}"] += int(o["hours_per_delivery"])
    busiest = max(weeks.values(), default=0)
    return {
        "ok": busiest <= spare_hours_week,
        "hours_needed_week": busiest,
        "spare_hours_week": spare_hours_week,
    }


def _with_flows(adj: service.Adjustments, flows: list[dict[str, Any]]) -> service.Adjustments:
    out = service.copy_adjustments(adj)
    for f in flows:
        out.extra.append(
            (date.fromisoformat(f["date"]), f["amount_cents"], f["label"], "opportunity")
        )
    return out


def cash_effect(
    inputs: service.Inputs, adj: service.Adjustments, flows: list[dict[str, Any]]
) -> dict[str, Any]:
    """The forecast with and without the order, and whether the up-front costs need financing."""
    base = service.run(inputs, adj)
    fc = service.run(inputs, _with_flows(adj, flows))
    costs = [f for f in flows if f["amount_cents"] < 0]
    receipts = [f for f in flows if f["amount_cents"] > 0]
    first_cost = min((f["date"] for f in costs), default=None)
    first_pay = min((f["date"] for f in receipts), default=None)
    up_front = sum(-f["amount_cents"] for f in costs if first_pay is None or f["date"] < first_pay)
    end = base.points[-1]["date"] if base.points else inputs.today.isoformat()
    inside = [f for f in flows if f["date"] <= end]
    # Only the extra depth the order causes needs financing (an existing gap is the plan's job).
    needed = max(0, -fc.lowest_balance_cents) - max(0, -base.lowest_balance_cents)
    financing = -(-needed // 10_000) * 10_000 if needed > 0 else 0  # up to the next €100
    return {
        "up_front_cents": up_front,
        "first_cost_date": first_cost,
        "first_payment_date": first_pay,
        "days_waiting": (
            (date.fromisoformat(first_pay) - date.fromisoformat(first_cost)).days
            if first_cost and first_pay
            else 0
        ),
        "net_in_horizon_cents": sum(f["amount_cents"] for f in inside),
        "lowest_without_cents": base.lowest_balance_cents,
        "lowest_without_date": base.lowest_date.isoformat(),
        "lowest_with_cents": fc.lowest_balance_cents,
        "lowest_with_date": fc.lowest_date.isoformat(),
        "needs_financing": financing > 0,
        "financing_cents": financing,
        "snippet": snippet(base, fc),
    }


def snippet(base: Forecast, fc: Forecast) -> list[dict[str, Any]]:
    """A weekly forecast line (with and without the order) for the partner's chart."""
    step = max(1, len(base.points) // SNIPPET_POINTS)
    return [
        {
            "date": str(b["date"]),
            "without_cents": b["balance_cents"],
            "with_cents": w["balance_cents"],
        }
        for b, w in list(zip(base.points, fc.points, strict=False))[::step]
    ]


def verified(invoices: list[Invoice], sales: list[Sale], today: date) -> dict[str, Any]:
    """The business's verified record on Jinius: invoices and marketplace deliveries."""
    year_ago = today - timedelta(days=365)
    recent = [
        i for i in invoices if i.issue_date >= year_ago and i.status != InvoiceStatus.CANCELLED
    ]
    paid = [i for i in recent if i.status == InvoiceStatus.PAID and i.paid_date]
    on_time = [i for i in paid if i.paid_date and i.paid_date <= i.due_date]
    days = [(i.paid_date - i.issue_date).days for i in paid if i.paid_date]
    since = today - timedelta(days=90)
    market = [s for s in sales if s.date >= since and "marketplace" in s.channel.lower()]
    return {
        "invoice_history": {
            "invoices": len(recent),
            "invoiced_cents": sum(i.amount_cents for i in recent),
            "paid": len(paid),
            "paid_on_time_pct": round(len(on_time) * 100 / len(paid)) if paid else None,
            "avg_days_to_pay": round(sum(days) / len(days)) if days else None,
            "overdue": sum(1 for i in recent if i.status == InvoiceStatus.OVERDUE),
            "public_sector": sum(1 for i in recent if i.customer_type == "public"),
        },
        "delivery_record": {
            "marketplace_orders_90d": len(market),
            "marketplace_cents_90d": sum(s.amount_cents for s in market),
            "disputes": 0,
            "mock": True,
        },
    }


def _factor(key: str, tone: str, en: str, el: str) -> dict[str, str]:
    return {"key": key, "tone": tone, "text": en, "text_el": el}


def risk(o: dict[str, Any], cap: dict[str, Any], cash: dict[str, Any], ver: dict[str, Any]) -> dict:
    """A plain A-E grade for this order, with its reasons in English and Greek."""
    f: list[dict[str, str]] = []
    low, low_d = cash["lowest_with_cents"], date.fromisoformat(cash["lowest_with_date"])
    if cash["needs_financing"]:
        amt = cash["financing_cents"]
        f.append(_factor("cash", "risk",
                         f"The ingredients deepen the forecast low point by about {eur(amt)}.",
                         f"Οι πρώτες ύλες βαθαίνουν το χαμηλότερο σημείο της πρόβλεψης κατά περίπου "
                         f"{eur(amt, 'el')}."))  # fmt: skip
    elif low < 0:
        f.append(_factor("cash", "watch",
                         f"A shortfall is forecast for {day(low_d)}; this order doesn't deepen it.",
                         f"Προβλέπεται έλλειμμα στις {day(low_d, 'el')}· αυτή η παραγγελία δεν το "
                         f"βαθαίνει."))  # fmt: skip
    else:
        f.append(_factor("cash", "good",
                         f"Cash stays above zero with this order (lowest {eur(low)}).",
                         f"Τα μετρητά μένουν πάνω από το μηδέν με την παραγγελία (χαμηλότερο "
                         f"{eur(low, 'el')})."))  # fmt: skip
    h, s = cap["hours_needed_week"], cap["spare_hours_week"]
    if cap["ok"]:
        f.append(_factor("capacity", "good", f"Needs {h} kitchen hours in its busiest week; {s} are free.",
                         f"Χρειάζεται {h} ώρες κουζίνας την πιο φορτωμένη εβδομάδα· είναι ελεύθερες {s}."))  # fmt: skip
    else:
        f.append(_factor("capacity", "risk", f"Needs {h} kitchen hours in one week; only {s} are free.",
                         f"Χρειάζεται {h} ώρες κουζίνας σε μία εβδομάδα· είναι ελεύθερες μόνο {s}."))  # fmt: skip
    m = o["margin_pct"]
    tone = "good" if m >= 40 else "watch" if m >= 25 else "risk"
    f.append(_factor("margin", tone, f"Gross margin {m:g}% after ingredients.",
                     f"Μικτό περιθώριο {str(m).replace('.', ',').removesuffix(',0')}% μετά τις πρώτες ύλες."))  # fmt: skip
    inv = ver["invoice_history"]
    if inv["invoices"]:
        f.append(_factor("history", "good" if not inv["overdue"] else "watch",
                         f"{inv['invoices']} invoices sent through Jinius in 12 months "
                         f"({eur(inv['invoiced_cents'])}).",
                         f"{inv['invoices']} τιμολόγια μέσω Jinius σε 12 μήνες "
                         f"({eur(inv['invoiced_cents'], 'el')})."))  # fmt: skip
    b = o["buyer"]
    if b["type"] == "public":
        f.append(_factor("buyer", "good", "Public-sector buyer: Jinius e-invoices are paid within 20 days.",
                         "Αγοραστής από το δημόσιο: τα ηλεκτρονικά τιμολόγια Jinius πληρώνονται εντός 20 ημερών."))  # fmt: skip
    elif b.get("rating") and b["rating"] >= 4.5:
        f.append(_factor("buyer", "good", f"Buyer rated {b['rating']:g} on Jinius after {b['orders_on_jinius']} orders.",
                         f"Ο αγοραστής έχει βαθμολογία {str(b['rating']).replace('.', ',')} στο Jinius μετά από "
                         f"{b['orders_on_jinius']} παραγγελίες."))  # fmt: skip
    else:
        f.append(_factor("buyer", "watch",
                         f"Buyer rated {b.get('rating') or '-'} on Jinius; asks for {o['requested_terms'].get('payment_days', 0)} days to pay.",
                         f"Βαθμολογία αγοραστή {str(b.get('rating') or '-').replace('.', ',')} στο Jinius· ζητά "
                         f"{o['requested_terms'].get('payment_days', 0)} ημέρες για πληρωμή."))  # fmt: skip
    score = 100 - sum(PENALTY[x["tone"]] for x in f)
    grade = next((g for g, floor in GRADE_FLOORS if score >= floor), "E")
    return {"grade": grade, "score": score, "factors": f}
