"""Recurring payment detection over categorised transactions.

A series is the same counterparty (normalised), the same direction, at least 3 occurrences, a
median gap of about a week (5-9 days) or a month (26-35 days), and amounts within ±15% of the
median. A counterparty with two price levels (a plan that went up, or two plans) is split into
amount clusters first, so "Netflix 15.99" and "Netflix 9.99" are two series.
"""

from __future__ import annotations

import re
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.categorise.rules import normalise

TOLERANCE = 0.15


@dataclass(frozen=True)
class Item:
    date: date
    amount_cents: int
    merchant: str
    category: str


@dataclass
class Series:
    key: str
    merchant: str
    category: str
    cadence: str  # weekly | monthly
    amount_cents: int  # latest amount (signed)
    median_cents: int
    previous_cents: int | None  # the amount before a price change, if any
    day: int  # day of month (monthly) or weekday (weekly)
    last: date
    count: int
    dates: list[date] = field(default_factory=list)

    @property
    def monthly_cents(self) -> int:
        """Monthly equivalent (signed)."""
        return round(self.amount_cents * 52 / 12) if self.cadence == "weekly" else self.amount_cents

    def next_dates(self, after: date, until: date) -> list[date]:
        out: list[date] = []
        if self.cadence == "weekly":
            d = self.last + timedelta(days=7)
            while d <= until:
                if d > after:
                    out.append(d)
                d += timedelta(days=7)
            return out
        y, m = self.last.year, self.last.month
        for _ in range(24):
            m += 1
            if m > 12:
                y, m = y + 1, 1
            d = _on_day(y, m, self.day)
            if d > until:
                break
            if d > after:
                out.append(d)
        return out


def _on_day(y: int, m: int, day: int) -> date:
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return min(date(y, m, 1) + timedelta(days=day - 1), nxt - timedelta(days=1))


def series_key(merchant: str) -> str:
    text = re.sub(r"\d+", "", normalise(merchant))
    return re.sub(r"[^a-zα-ω]+", "-", text).strip("-")[:48] or "unknown"


def _clusters(items: list[Item]) -> list[list[Item]]:
    """Group by amount: an item joins the cluster whose median is within ±15%."""
    clusters: list[list[Item]] = []
    for it in sorted(items, key=lambda i: abs(i.amount_cents)):
        for c in clusters:
            med = statistics.median(abs(x.amount_cents) for x in c)
            if med and abs(abs(it.amount_cents) - med) <= TOLERANCE * med:
                c.append(it)
                break
        else:
            clusters.append([it])
    return clusters


def _series(key: str, items: list[Item]) -> Series | None:
    items = sorted(items, key=lambda i: i.date)
    if len(items) < 3:
        return None
    gaps = [(b.date - a.date).days for a, b in zip(items, items[1:], strict=False)]
    gap = statistics.median(gaps)
    if 5 <= gap <= 9:
        cadence, day = "weekly", items[-1].date.weekday()
    elif 26 <= gap <= 35:
        cadence, day = "monthly", int(statistics.median(i.date.day for i in items[-4:]))
    else:
        return None
    amounts = [i.amount_cents for i in items]
    med = int(statistics.median(amounts))
    return Series(
        key=key,
        merchant=items[-1].merchant,
        category=items[-1].category,
        cadence=cadence,
        amount_cents=items[-1].amount_cents,
        median_cents=med,
        previous_cents=None,
        day=day,
        last=items[-1].date,
        count=len(items),
        dates=[i.date for i in items],
    )


def detect(items: list[Item]) -> list[Series]:
    """Recurring series, biggest monthly amount first."""
    groups: dict[tuple[str, bool], list[Item]] = defaultdict(list)
    for it in items:
        if it.amount_cents == 0:
            continue
        groups[(series_key(it.merchant), it.amount_cents > 0)].append(it)
    found: list[Series] = []
    for (key, _incoming), group in groups.items():
        clusters = _clusters(group)
        made: list[Series] = []
        for i, c in enumerate(sorted(clusters, key=lambda c: min(x.date for x in c))):
            s = _series(key if not made else f"{key}-{i + 1}", c)
            if s:
                made.append(s)
        # A price change: one cluster stops and another continues on the same schedule.
        for older, newer in zip(made, made[1:], strict=False):
            if older.last < newer.dates[0] and abs(newer.amount_cents) > abs(older.amount_cents):
                if (newer.dates[0] - older.last).days <= 40:
                    newer.previous_cents = older.amount_cents
                    newer.dates = older.dates + newer.dates
                    newer.count += older.count
                    older.count = 0
        for s in made:
            if not s.count:
                continue
            if s.previous_cents is None:
                # Within one cluster the latest charge can still be a rise (±15% matches).
                own = sorted(
                    (it for c in clusters for it in c if it.date in s.dates), key=lambda i: i.date
                )
                rise = price_rise(own)
                if rise:
                    s.previous_cents = rise[0]
            found.append(s)
    found.sort(key=lambda s: -abs(s.monthly_cents))
    return found


def price_rise(group: list[Item]) -> tuple[int, int] | None:
    """(previous, latest) when the latest charge is at least 5% (and 50 cents) above the last
    different amount before it, e.g. 10.99, 10.99, 11.99, 11.99 -> (10.99, 11.99)."""
    items = sorted(group, key=lambda i: i.date)
    if len(items) < 2:
        return None
    last = items[-1].amount_cents
    prev = next((i.amount_cents for i in reversed(items[:-1]) if i.amount_cents != last), None)
    if prev is None:
        return None
    if abs(prev) and abs(last) >= abs(prev) * 1.05 and abs(last) - abs(prev) >= 50:
        return prev, last
    return None
