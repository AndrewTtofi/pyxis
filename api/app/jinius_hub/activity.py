"""J5: what flows through Jinius, on one screen. Read only.

Invoices sent, paid and overdue (every issued invoice goes out on Jinius); public-sector invoices
and the 20-day payment promise for e-invoices sent through Jinius; tenders; supplier invitations;
marketplace orders and the shop. The Collections agent's public-sector nudge (J1) shows here when
it exists, but this module never proposes it.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.demo import scenario
from app.integrations.jinius.base import InvoiceStatus, JiniusClient, JiniusUnavailable
from app.jinius_hub import invites, tenders
from app.jinius_hub.text import MOCK_NOTE, MOCK_NOTE_EL
from app.models import Proposal

PUBLIC_PAY_DAYS = 20  # government e-invoices through Jinius are prioritised for payment in 20 days
ORDERS_DAYS = 30
# Fallback when the scenario has no `public_sector` flag on its customers.
PUBLIC_WORDS = ("school", "primary", "canteen", "municipal", "ministry", "δήμος", "σχολ")


def public_sector_ids() -> set[str]:
    flagged = {c.customer_id for c in scenario.CUSTOMERS if getattr(c, "public_sector", False)}
    if flagged:
        return flagged
    return {
        c.customer_id for c in scenario.CUSTOMERS if any(w in c.name.lower() for w in PUBLIC_WORDS)
    }


def _j1_nudges(db: Session) -> list[dict[str, Any]]:
    """The Collections agent's public-sector proposals (J1), if that agent has made any."""
    rows = db.scalars(
        select(Proposal).where(Proposal.agent == "collections", Proposal.status != "expired")
    ).all()
    out = []
    for p in rows:
        if "jinius" not in p.kind and "public" not in p.kind:
            continue
        out.append(
            {
                "id": p.id,
                "kind": p.kind,
                "status": p.status,
                "title": p.title,
                "title_el": p.title_el,
                "impact_cents": p.impact_cents,
            }
        )
    return out


async def activity(db: Session, jinius: JiniusClient, today: date) -> dict[str, Any]:
    invoices = await jinius.list_invoices()
    paid = [i for i in invoices if i.status == InvoiceStatus.PAID]
    unpaid = [i for i in invoices if i.status in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE)]
    overdue = [i for i in unpaid if i.status == InvoiceStatus.OVERDUE or i.due_date < today]
    public_ids = public_sector_ids()
    public = []
    for i in sorted(invoices, key=lambda i: i.issue_date, reverse=True):
        if i.customer_id not in public_ids:
            continue
        promise = i.issue_date + timedelta(days=PUBLIC_PAY_DAYS)
        days_to_pay = (i.paid_date - i.issue_date).days if i.paid_date else None
        public.append(
            {
                "invoice_id": i.invoice_id,
                "number": i.number,
                "customer_name": i.customer_name,
                "amount_cents": i.amount_cents,
                "issue_date": i.issue_date.isoformat(),
                "due_date": i.due_date.isoformat(),
                "promise_date": promise.isoformat(),
                "status": i.status.value,
                "paid_date": i.paid_date.isoformat() if i.paid_date else None,
                "days_to_pay": days_to_pay,
                "within_promise": days_to_pay <= PUBLIC_PAY_DAYS
                if days_to_pay is not None
                else None,
            }
        )
    sales = await jinius.list_sales(today - timedelta(days=ORDERS_DAYS), today)
    try:
        sup = await invites.suppliers(db, jinius)
        tnd = await tenders.list_out(db, jinius)
        shop = await jinius.get_shop()
        available = True
    except JiniusUnavailable:
        sup = {"items": [], "to_invite": 0, "invited": 0, "on_jinius": 0}
        tnd = {"items": [], "open": 0, "replies_in": 0, "awarded": 0, "awarded_year_cents": 0}
        shop, available = None, False
    return {
        "as_of": today.isoformat(),
        "network_available": available,
        "invoices": {
            "sent": len(invoices),
            "sent_cents": sum(i.amount_cents for i in invoices),
            "paid": len(paid),
            "paid_cents": sum(i.amount_cents for i in paid),
            "open": len(unpaid) - len(overdue),
            "open_cents": sum(i.amount_cents for i in unpaid)
            - sum(i.amount_cents for i in overdue),
            "overdue": len(overdue),
            "overdue_cents": sum(i.amount_cents for i in overdue),
        },
        "public_sector": {
            "pay_days": PUBLIC_PAY_DAYS,
            "invoices": public[:6],
            "count": len(public),
            "unpaid_cents": sum(
                p["amount_cents"] for p in public if p["status"] in ("open", "overdue")
            ),
            "nudges": _j1_nudges(db),
        },
        "tenders": {
            "requested": len(tnd["items"]),
            "waiting": tnd["open"],
            "replies_in": tnd["replies_in"],
            "awarded": tnd["awarded"],
            "awarded_year_cents": tnd["awarded_year_cents"],
        },
        "suppliers": {
            "on_jinius": sup["on_jinius"],
            "invited": sup["invited"],
            "to_invite": sup["to_invite"],
        },
        "marketplace": {
            "orders": len(sales),
            "orders_cents": sum(s.amount_cents for s in sales),
            "days": ORDERS_DAYS,
            "shop_status": shop.status if shop else None,
            "shop_products": len(shop.products) if shop else 0,
        },
        "source_note": MOCK_NOTE,
        "source_note_el": MOCK_NOTE_EL,
    }
