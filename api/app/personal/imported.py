"""The personal scenario built from an imported Bank of Cyprus statement (docs/own-data.md).

Fills the same `PersonalScenario` the demo uses, so every personal endpoint works unchanged:
accounts and balances, categorised transactions, recurring payments (subscriptions, upcoming
bills, the salary), budgets defaulting to the 3-month average.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select

from app.categorise import Item, detect, normalise
from app.personal.scenario import (
    VARIABLE,
    PersonalScenario,
    Subscription,
    Tx,
    month_end,
    month_start,
)

FULL_MONTH_SLACK_DAYS = 3  # a month counts as covered if the file starts/ends within 3 days


@dataclass(frozen=True)
class Line:
    account: str
    date: date
    amount_cents: int
    description: str
    counterparty: str
    category: str


def _ym(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def covered_months(first: date, last: date, n: int = 3) -> list[str]:
    """Up to `n` full calendar months inside [first, last], newest first."""
    out: list[str] = []
    m = month_start(last)
    while len(out) < n and m >= month_start(first):
        start_ok = (m - first).days >= -FULL_MONTH_SLACK_DAYS
        end_ok = (last - month_end(m)).days >= -FULL_MONTH_SLACK_DAYS
        if start_ok and end_ok:
            out.append(_ym(m))
        m = month_start(m - timedelta(days=1))
    return out or [_ym(last)]


def _engine_ids(accounts: dict[str, dict[str, Any]]) -> dict[str, str]:
    """The engine names the main accounts cur / sav / card; extra ones get a number."""
    ids: dict[str, str] = {}
    used: set[str] = set()
    base = {"current": "cur", "savings": "sav", "card": "card"}
    for acc_id, a in accounts.items():
        name = base.get(a.get("kind", "current"), "cur")
        n, candidate = 1, name
        while candidate in used:
            n += 1
            candidate = f"{name}{n}"
        used.add(candidate)
        ids[acc_id] = candidate
    return ids


def build_imported(
    lines: Iterable[Line],
    ws_state: dict[str, Any],
    owner_name: str = "",
    today: date | None = None,
) -> PersonalScenario:
    today = today or date.today()
    lines = sorted(lines, key=lambda r: r.date)
    accounts_state: dict[str, dict[str, Any]] = ws_state.get("accounts") or {}
    ids = _engine_ids(accounts_state)
    accounts = [
        {
            "id": ids[acc_id],
            "kind": a.get("kind", "current"),
            "name": a.get("name") or "Account",
            "name_el": a.get("name_el") or a.get("name") or "Λογαριασμός",
            "iban_masked": a.get("iban_masked", ""),
            "base_cents": int(a.get("balance_cents") or 0),
        }
        for acc_id, a in accounts_state.items()
    ]
    txs = [
        Tx(f"it{i + 1}", r.date, r.counterparty or r.description, r.category, r.amount_cents)
        for i, r in enumerate(lines)
    ]
    first = lines[0].date if lines else today
    last = lines[-1].date if lines else today
    months = covered_months(first, last)

    series = detect(
        [Item(r.date, r.amount_cents, r.counterparty or r.description, r.category) for r in lines]
    )
    # Only series still running: the last payment within ~1.5 cycles of the end of the file.
    series = [s for s in series if (last - s.last).days <= (12 if s.cadence == "weekly" else 45)]
    subs = _subscriptions(
        [s for s in series if s.category == "subscriptions" and s.amount_cents < 0]
    )

    spend: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for t in txs:
        if t.amount_cents < 0 and t.category not in ("transfers", "income"):
            spend[_ym(t.date)][t.category] -= t.amount_cents
    budgets = {}
    for cat in VARIABLE:
        avg = sum(spend[m][cat] for m in months) / len(months)
        if avg >= 1_000:
            budgets[cat] = int(round(avg / 1_000) * 1_000)  # to the nearest €10

    name = " ".join((owner_name or "").split())
    return PersonalScenario(
        today=today,
        transactions=txs,
        demo=False,
        person={"name": name, "first_name": name.split()[0] if name else ""},
        accounts=accounts,
        subscriptions=subs,
        default_budgets=budgets,
        recurring=series,
        months=months,
        data_until=last if lines else None,
    )


def _subscriptions(series: list) -> list[Subscription]:
    subs: list[Subscription] = []
    by_merchant: dict[str, list] = defaultdict(list)
    for s in series:
        by_merchant[normalise(s.merchant)].append(s)
    for group in by_merchant.values():
        group.sort(key=lambda s: s.amount_cents)  # most expensive (most negative) first
        for i, s in enumerate(group):
            monthly = -s.monthly_cents
            prev = -s.previous_cents if s.previous_cents else None
            flag = None
            if i > 0:
                flag = "duplicate"  # the cheaper of two plans with the same merchant
            elif prev and monthly > prev:
                flag = "price_rise"
            subs.append(
                Subscription(
                    key=s.key,
                    merchant=s.merchant,
                    category="subscriptions",
                    monthly_cents=monthly,
                    day=s.day if s.cadence == "monthly" else min(28, s.last.day),
                    last_used_days_ago=None,
                    previous_cents=prev,
                    flag=flag,
                )
            )
    return subs


# ---- Loading from the database (cached per import version) -------------------------------
_cache: dict[tuple, PersonalScenario] = {}


def load_imported() -> PersonalScenario | None:
    """The imported personal scenario, or None when the personal source isn't `import`."""
    from app import sources
    from app.db import SessionLocal
    from app.models import BusinessProfile, ImportedTransaction

    if sources.current_source("personal") != "import":
        return None  # the common case, without touching the database
    with SessionLocal() as db:
        ws = sources.workspace_state(db, "personal")
        if ws["source"] != "import":
            return None
        profile = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
        owner = profile.owner_name if profile else ""
        key = (ws.get("version"), owner, date.today())
        if key in _cache:
            return _cache[key]
        rows = db.scalars(
            select(ImportedTransaction)
            .where(ImportedTransaction.workspace == "personal")
            .order_by(
                ImportedTransaction.on_date, ImportedTransaction.account, ImportedTransaction.seq
            )
        ).all()
        lines = [
            Line(r.account, r.on_date, r.amount_cents, r.description, r.counterparty, r.category)
            for r in rows
        ]
    sc = build_imported(lines, ws, owner)
    _cache.clear()
    _cache[key] = sc
    return sc
