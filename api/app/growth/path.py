"""The 12-month balance path for the overview: as it is, with Pyxis's plan, with the growth package.

Pure functions, no I/O. The first three months come from the daily 90-day forecast (where it
exists); after the forecast horizon each line is extended month by month with the growth plan's
baseline (operating cash a month from the business's own history and seasonality) plus anything
already booked beyond the horizon (the bridge loan's repayments, the owner's what-ifs). The growth
line is the plan line plus the growth package's extra cash after its equipment-loan repayments.
"""

from __future__ import annotations

import calendar
from datetime import date

from pydantic import BaseModel

from app.demo.scenario import SEASON
from app.growth.plan import GrowthPlan


class PathPoint(BaseModel):
    date: date
    as_is_cents: int
    plan_cents: int
    growth_cents: int
    source: str  # "forecast" (daily forecast) | "estimate" (monthly extension)


class Why(BaseModel):
    """Why February dips, in growth terms (all from data)."""

    busiest_month: int  # 1..12
    busiest_month_uplift_pct: int  # vs a normal month
    peak_share_pct: float  # share of a week's sales on Friday and Saturday
    big_bill_supplier: str | None
    big_bill_cents: int | None
    big_bill_date: date | None
    vat_cents: int | None
    vat_date: date | None
    overdue_cents: int


def _month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def month_ends(months: list[str]) -> list[date]:
    return [_month_end(int(m[:4]), int(m[5:])) for m in months]


def _fraction_through(month: str, d: date) -> float:
    """How much of `month` ("YYYY-MM") has passed by the end of day `d` (0..1)."""
    y, m = int(month[:4]), int(month[5:])
    dim = calendar.monthrange(y, m)[1]
    if (d.year, d.month) < (y, m):
        return 0.0
    if (d.year, d.month) > (y, m):
        return 1.0
    return d.day / dim


def _between(month: str, a: date, b: date) -> float:
    """The share of `month` that lies in the days (a, b]."""
    return max(0.0, _fraction_through(month, b) - _fraction_through(month, a))


def extend(
    daily: dict[date, int],
    horizon_end: date,
    months: list[str],
    baseline_month_cents: list[int],
    extra: list[tuple[date, int]],
    d: date,
) -> int:
    """The balance at the end of day `d`: daily forecast if covered, else extended monthly."""
    if d <= horizon_end:
        return daily[d]
    balance = daily[horizon_end]
    for m, cents in zip(months, baseline_month_cents, strict=True):
        balance += cents * _between(m, horizon_end, d)
    balance += sum(c for on, c in extra if horizon_end < on <= d)
    return round(balance)


def growth_extra(plan: GrowthPlan, d: date) -> int:
    """The growth package's cumulative extra cash after its repayments, by the end of day `d`."""
    net = [
        w - b for w, b in zip(plan.with_plan_month_cents, plan.baseline_month_cents, strict=True)
    ]
    return round(sum(n * _fraction_through(m, d) for m, n in zip(plan.months, net, strict=True)))


def build_path(
    *,
    today: date,
    opening_cents: int,
    horizon_end: date,
    as_is_daily: dict[date, int],
    plan_daily: dict[date, int],
    as_is_extra: list[tuple[date, int]],
    plan_extra: list[tuple[date, int]],
    plan: GrowthPlan,
    dip_date: date | None,
) -> list[PathPoint]:
    """Today, the February low point (if there is one), then each month-end for 12 months."""
    dates = month_ends(plan.months)
    if dip_date and today < dip_date <= horizon_end and dip_date not in dates:
        dates.append(dip_date)
    dates.sort()

    points = [
        PathPoint(
            date=today,
            as_is_cents=opening_cents,
            plan_cents=opening_cents,
            growth_cents=opening_cents,
            source="forecast",
        )
    ]
    for d in dates:
        as_is = extend(
            as_is_daily, horizon_end, plan.months, plan.baseline_month_cents, as_is_extra, d
        )
        with_plan = extend(
            plan_daily, horizon_end, plan.months, plan.baseline_month_cents, plan_extra, d
        )
        points.append(
            PathPoint(
                date=d,
                as_is_cents=as_is,
                plan_cents=with_plan,
                growth_cents=with_plan + growth_extra(plan, d),
                source="forecast" if d <= horizon_end else "estimate",
            )
        )
    return points


def busiest_month() -> tuple[int, int]:
    """The busiest month in the seasonality and how much busier it is than a normal month."""
    month = max(SEASON, key=lambda m: SEASON[m])
    return month, round((SEASON[month] - 1) * 100)
