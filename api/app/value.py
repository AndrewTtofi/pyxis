"""Money Pyxis found you: what the owner said yes to, in euros a year, and what more is waiting.

Read only. Every euro comes from a figure another part of Pyxis already showed the owner when
they decided, and from a decision they made (the audit log has each one):

Business
- Cheaper same-quality suppliers the owner asked for prices from (`/offers/savings`, status
  `switched`): the offer's own `saving_year_cents`. Expected: the supplier still has to confirm.
- Overdraft costs the free fixes avoided (executed reminders and moved bills): the overdraft
  interest of the forecast without Pyxis's plan minus the one with it (`overdraft_interest` from
  the Financing page, same rate), plus the arrangement fee when the plan closes the gap. Estimate.
- The growth plan, once applied: its year-one net gain (`net_year_cents`, after repayments) minus
  the supplier lever (already counted above as switches, or still waiting). Expected.
- Not counted: VAT set aside (it is the tax office's money), the bridge loan (it costs interest),
  money brought in sooner by reminders (it was already the owner's; shown as `sooner_cents`).

Personal
- Approved savings suggestions (`yearly_saving_cents`): cancelled or cheaper subscriptions
  (exact), idle cash moved to savings (interest, estimate), round-ups and budgets (estimate).
- Spending tips approved with a yearly figure (the fuel cashback card: expected).
- Jinius deals the person asked for (`/offers/savings?workspace=personal`, `switched`): expected.

Waiting: the open suggestions of the same kinds, with their stated yearly figure.
Contract: docs/value-api.md.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.forecast import service
from app.forecast.engine import Forecast
from app.models import AuditLog, GrowthState, Proposal

Kind = Literal["saved", "avoided", "earned"]
Basis = Literal["exact", "estimate", "expected"]

# Plan rows that are borrowing, not a fix: the overdraft they avoid is not "found" money.
LOAN_KINDS = ("financing", "financing_repayment", "loan")
FIX_KINDS = ("collections.reminder", "payments.reschedule")

EXPLAIN = (
    "Pyxis counts only what you said yes to, at the yearly figure the suggestion showed you. "
    "Estimates and savings a supplier still has to confirm are marked. Money set aside for VAT "
    "and loans are not counted."
)
EXPLAIN_EL = (
    "Η Pyxis μετρά μόνο ό,τι εγκρίνατε, με το ετήσιο ποσό που σας έδειξε η πρόταση. Οι εκτιμήσεις "
    "και οι εξοικονομήσεις που πρέπει να επιβεβαιώσει ο προμηθευτής σημειώνονται. Τα χρήματα που "
    "κρατήθηκαν για ΦΠΑ και τα δάνεια δεν μετρούν."
)


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def item(
    source: str,
    ref: str,
    label: str,
    label_el: str,
    yearly_cents: int,
    kind: Kind,
    basis: Basis,
    at: datetime | None,
    href: str,
) -> dict[str, Any]:
    return {
        "source": source,
        "ref": ref,
        "label": label,
        "label_el": label_el,
        "yearly_cents": int(yearly_cents),
        "kind": kind,
        "basis": basis,
        "at": at.isoformat() if at else None,
        "href": href,
    }


def _audit_times(db: Session, actions: tuple[str, ...]) -> dict[tuple[str, str], datetime]:
    """When each decision was made: (action, entity id) -> the latest audit entry's time."""
    rows = db.execute(
        select(AuditLog.action, AuditLog.entity_id, AuditLog.created_at).where(
            AuditLog.action.in_(actions)
        )
    ).all()
    out: dict[tuple[str, str], datetime] = {}
    for action, entity, at in rows:
        key = (action, entity or "")
        if key not in out or at > out[key]:
            out[key] = at
    return out


def offer_items(offers: dict, workspace: str, times: dict, href: str) -> tuple[list, list]:
    """(found, waiting) from an /offers/savings response."""
    found, waiting = [], []
    for i in offers.get("items", []):
        supplier = i["candidate"]["supplier"]
        label = f"{_cap(i['label'])} from {supplier}"
        label_el = f"{_cap(i['label_el'])} από {supplier}"
        if i["status"] == "switched":
            found.append(
                item(
                    "offers",
                    i["id"],
                    label,
                    label_el,
                    i["saving_year_cents"],
                    "saved",
                    "expected",
                    times.get(("offers.switch", i["id"])),
                    href,
                )
            )
        elif i["status"] == "open" and i["saving_year_cents"] > 0:
            waiting.append(
                item(
                    "offers",
                    i["id"],
                    f"Ask {supplier} for prices: {i['label']}",
                    f"Ζητήστε τιμές από {supplier}: {i['label_el']}",
                    i["saving_year_cents"],
                    "saved",
                    "expected",
                    None,
                    href,
                )
            )
    return found, waiting


def overdraft_cost(f: Forecast) -> int:
    """Overdraft interest (and fee) the Financing page would quote for this forecast."""
    from app.routers.financing import (
        OVERDRAFT_APR,
        OVERDRAFT_FEE_MIN,
        OVERDRAFT_FEE_RATE,
        overdraft_interest,
        round_up,
    )

    interest, _ = overdraft_interest(f.points, OVERDRAFT_APR)
    need = round_up(f.gap_cents)
    fee = max(OVERDRAFT_FEE_MIN, round(need * OVERDRAFT_FEE_RATE)) if need else 0
    return interest + fee


def interest_item(db: Session, inputs: service.Inputs) -> tuple[dict | None, int]:
    """(the overdraft cost the free fixes avoid, the money brought in sooner by reminders)."""
    fixes = list(
        db.scalars(
            select(Proposal).where(Proposal.status == "executed", Proposal.kind.in_(FIX_KINDS))
        ).all()
    )
    sooner = sum(
        int((p.payload or {}).get("amount_cents", 0))
        for p in fixes
        if p.kind == "collections.reminder"
    )
    if not fixes:
        return None, sooner
    rows = [r for r in service.active_adjustments(db) if r.kind not in LOAN_KINDS]
    with_plan = service.run(inputs, service.adjustments_from_rows(inputs, rows))
    baseline = service.run(inputs, service.baseline_adjustments(db, inputs))
    avoided = max(0, overdraft_cost(baseline) - overdraft_cost(with_plan))
    if avoided == 0:
        return None, sooner
    reminders = sum(1 for p in fixes if p.kind == "collections.reminder")
    moved = len(fixes) - reminders
    parts_en, parts_el = [], []
    if reminders:
        parts_en.append(f"{reminders} reminder{'s' if reminders != 1 else ''}")
        parts_el.append(
            f"{reminders} υπενθύμιση" if reminders == 1 else f"{reminders} υπενθυμίσεις"
        )
    if moved:
        parts_en.append(f"{moved} bill{'s' if moved != 1 else ''} moved")
        parts_el.append(
            f"{moved} λογαριασμός μετατέθηκε" if moved == 1 else f"{moved} λογαριασμοί μετατέθηκαν"
        )
    last = max((p.executed_at for p in fixes if p.executed_at), default=None)
    return (
        item(
            "plan",
            "overdraft",
            f"Overdraft costs avoided ({' and '.join(parts_en)})",
            f"Κόστος υπερανάληψης που αποφύγατε ({' και '.join(parts_el)})",
            avoided,
            "avoided",
            "estimate",
            last,
            "/cashflow#plan",
        ),
        sooner,
    )


async def growth_item(db: Session, inputs: service.Inputs) -> dict | None:
    row = db.scalars(select(GrowthState).order_by(GrowthState.id).limit(1)).first()
    app_ = (row.data or {}).get("application") if row else None
    if not app_:
        return None
    net = int(app_.get("net_year_cents", 0))
    levers = list(app_.get("levers", []))
    if "suppliers" in levers:
        # Supplier savings are counted as switches (or wait there): leave them out here.
        from app.growth.plan import Assumptions
        from app.routers.growth import _plan_for

        plan = await _plan_for(
            db,
            inputs,
            Assumptions(
                include_oven="oven" in levers,
                include_marketplace="marketplace" in levers,
                include_suppliers=True,
                include_counter="counter" in levers,
                counter_location=app_.get("counter_location") or "",
            ),
        )
        net -= next((lv.gain_year_cents for lv in plan.levers if lv.id == "suppliers"), 0)
    if net <= 0:
        return None
    at = app_.get("submitted_at")
    return item(
        "growth",
        str(app_.get("ref", "growth")),
        "Growth plan, first year after repayments",
        "Πλάνο ανάπτυξης, πρώτος χρόνος μετά τις δόσεις",
        net,
        "earned",
        "expected",
        datetime.fromisoformat(at) if at else None,
        "/financing#grow",
    )


def summary(found: list[dict], waiting: list[dict], sooner_cents: int = 0) -> dict[str, Any]:
    found = sorted(found, key=lambda i: (-i["yearly_cents"], i["ref"]))
    waiting = sorted(waiting, key=lambda i: (-i["yearly_cents"], i["ref"]))
    top = waiting[0] if waiting else None
    return {
        "found_year_cents": sum(i["yearly_cents"] for i in found),
        "items": found,
        "waiting_cents": sum(i["yearly_cents"] for i in waiting),
        "waiting_count": len(waiting),
        "waiting": waiting,
        "next": {"label": top["label"], "label_el": top["label_el"], "href": top["href"]}
        if top
        else None,
        "sooner_cents": sooner_cents,
        "explain": EXPLAIN,
        "explain_el": EXPLAIN_EL,
    }


# ---- Personal -------------------------------------------------------------------------
SUGGESTION_KIND: dict[str, tuple[Kind, Basis]] = {
    "cancel_subscription": ("saved", "exact"),
    "switch_plan": ("saved", "exact"),
    "move_idle_cash": ("earned", "estimate"),
    "round_up": ("saved", "estimate"),
    "budget": ("saved", "estimate"),
}


def personal(suggestions: list[dict], tips: list[dict], offers: dict, times: dict) -> dict:
    found, waiting = [], []
    for s in suggestions:
        cents = int(s.get("yearly_saving_cents", 0))
        if cents <= 0:
            continue
        kind, basis = SUGGESTION_KIND.get(s["kind"], ("saved", "estimate"))
        if s["status"] == "approved":
            found.append(
                item(
                    "suggestion",
                    s["id"],
                    s["title"],
                    s["title_el"],
                    cents,
                    kind,
                    basis,
                    times.get(("personal.suggestion.approved", s["id"])),
                    "/personal/save",
                )
            )
        elif s["status"] == "proposed":
            waiting.append(
                item(
                    "suggestion",
                    s["id"],
                    s["action_label"],
                    s["action_label_el"],
                    cents,
                    kind,
                    basis,
                    None,
                    "/personal/save",
                )
            )
    for t in tips:
        # Only tips Pyxis acts on (a "do" action) with a yearly figure; swaps are counted as deals.
        if t.get("figure") != "year" or t["action"]["type"] != "do" or t["figure_cents"] <= 0:
            continue
        common = (t["figure_cents"], "earned", "expected")
        if t["status"] == "approved":
            found.append(
                item(
                    "tip",
                    t["id"],
                    t["title"],
                    t["title_el"],
                    *common,
                    times.get(("personal.tip.approved", t["id"])),
                    "/personal/spending",
                )
            )
        elif t["status"] == "proposed":
            waiting.append(
                item(
                    "tip",
                    t["id"],
                    t["action"]["label"],
                    t["action"]["label_el"],
                    *common,
                    None,
                    "/personal/spending",
                )
            )
    f, w = offer_items(offers, "personal", times, "/personal/offers")
    return summary(found + f, waiting + w)


PERSONAL_ACTIONS = ("personal.suggestion.approved", "personal.tip.approved", "offers.switch")
