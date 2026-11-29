"""Campaigns: do the promoted products sell more during a campaign, and do they earn more?

A campaign is compared with the four weeks before it, on the same products: each campaign day is
expected to sell what the same weekday sold on average in those weeks. Closed days and days when
one of the products was in another campaign are left out of the comparison.
"""

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

BASELINE_WEEKS = 4


@dataclass(frozen=True)
class DayFigures:
    units: float = 0.0
    revenue: float = 0.0
    profit: float = 0.0


@dataclass(frozen=True)
class Comparison:
    """Sums over the campaign days: what happened and what ordinary weeks would have given."""

    actual: DayFigures
    expected: DayFigures


def days_between(first: date, last: date) -> list[date]:
    return [first + timedelta(days=offset) for offset in range((last - first).days + 1)]


def baseline_days(start: date, busy: set[date], closed: set[date], first_day: date) -> list[date]:
    """The four weeks before a campaign, inside the data, without closed or busy days."""
    weeks_before = days_between(start - timedelta(days=7 * BASELINE_WEEKS), start - timedelta(days=1))
    return [day for day in weeks_before if day >= first_day and day not in closed and day not in busy]


def weekday_means(sales: dict[date, DayFigures], picked: list[date]) -> dict[int, DayFigures]:
    """Average units, revenue and profit per weekday (0 = Monday) over the picked days."""
    by_weekday: dict[int, list[DayFigures]] = defaultdict(list)
    for day in picked:
        by_weekday[day.weekday()].append(sales.get(day, DayFigures()))
    return {
        weekday: DayFigures(
            units=statistics.mean(f.units for f in figures),
            revenue=statistics.mean(f.revenue for f in figures),
            profit=statistics.mean(f.profit for f in figures),
        )
        for weekday, figures in by_weekday.items()
    }


def compare(
    sales: dict[date, DayFigures], campaign: list[date], means: dict[int, DayFigures], closed: set[date]
) -> Comparison:
    """Campaign days against their weekday averages; days without a comparable weekday are skipped."""
    actual = [0.0, 0.0, 0.0]
    expected = [0.0, 0.0, 0.0]
    for day in campaign:
        if day in closed or day.weekday() not in means:
            continue
        sold, usual = sales.get(day, DayFigures()), means[day.weekday()]
        for index, (now, before) in enumerate(
            ((sold.units, usual.units), (sold.revenue, usual.revenue), (sold.profit, usual.profit))
        ):
            actual[index] += now
            expected[index] += before
    return Comparison(DayFigures(*actual), DayFigures(*expected))


def change_pct(actual: float, expected: float) -> float | None:
    """Change against the expected value, in percent; None when the expected value is zero or negative."""
    if expected <= 0:
        return None
    return round(100 * (actual - expected) / expected, 1)
