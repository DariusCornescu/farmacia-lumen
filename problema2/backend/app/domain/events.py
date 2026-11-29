"""Holidays and the start of school, and how sales around them compare with ordinary weeks.

For each event the two weeks before and the two weeks after are compared with ordinary days:
weeks 3 to 6 before and after the event, leaving out closed days and the windows of other events.
Each window day is expected to sell what the same weekday sells on average on those ordinary days.
"""

import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

WINDOW_DAYS = 14
BASELINE_WEEKS = (3, 6)


@dataclass(frozen=True)
class Event:
    name: str
    day: date
    kind: str  # 'sărbătoare' or 'școală'


# School and university start dates are the usual calendar, not read from the data.
EVENTS = (
    Event("1 Iunie 2025", date(2025, 6, 1), "sărbătoare"),
    Event("Început an școlar 2025", date(2025, 9, 8), "școală"),
    Event("Început an universitar 2025", date(2025, 10, 1), "școală"),
    Event("Crăciun 2025", date(2025, 12, 25), "sărbătoare"),
    Event("Anul Nou 2026", date(2026, 1, 1), "sărbătoare"),
    Event("Paște 2026", date(2026, 4, 12), "sărbătoare"),
    Event("1 Iunie 2026", date(2026, 6, 1), "sărbătoare"),
    Event("Început an școlar 2026", date(2026, 9, 7), "școală"),
    Event("Început an universitar 2026", date(2026, 10, 1), "școală"),
)

DailySales = dict[date, float]


def days_between(first: date, last: date) -> list[date]:
    return [first + timedelta(days=offset) for offset in range((last - first).days + 1)]


def windows(event: Event, first_day: date, last_day: date) -> tuple[list[date], list[date]]:
    """The two weeks before the event and the two weeks from it, cut to the days of the data."""
    before = days_between(event.day - timedelta(days=WINDOW_DAYS), event.day - timedelta(days=1))
    after = days_between(event.day, event.day + timedelta(days=WINDOW_DAYS - 1))

    def inside(days: list[date]) -> list[date]:
        return [day for day in days if first_day <= day <= last_day]

    return inside(before), inside(after)


def event_days(events: Iterable[Event]) -> set[date]:
    """Every day inside the four-week window of any event."""
    covered: set[date] = set()
    for event in events:
        covered.update(
            days_between(event.day - timedelta(days=WINDOW_DAYS), event.day + timedelta(days=WINDOW_DAYS - 1))
        )
    return covered


def baseline_days(
    event: Event, busy: set[date], closed: set[date], first_day: date, last_day: date
) -> list[date]:
    """Ordinary days for an event: weeks 3-6 before its window and after it, inside the data,
    leaving out closed days and days inside another event's window."""
    low, high = BASELINE_WEEKS
    picked = []
    for week in range(low, high + 1):
        for offset in range(7):
            shift = (week - low) * 7 + offset
            before = event.day - timedelta(days=WINDOW_DAYS + shift + 1)
            after = event.day + timedelta(days=WINDOW_DAYS + shift)
            for day in (before, after):
                if first_day <= day <= last_day and day not in closed and day not in busy:
                    picked.append(day)
    return picked


def weekday_means(sales: DailySales, picked: list[date]) -> dict[int, float]:
    """Average sales per weekday (0 = Monday) over the picked days."""
    by_weekday: dict[int, list[float]] = defaultdict(list)
    for day in picked:
        by_weekday[day.weekday()].append(sales.get(day, 0.0))
    return {weekday: statistics.mean(values) for weekday, values in by_weekday.items()}


def uplift_pct(
    sales: DailySales, window: list[date], expected_by_weekday: dict[int, float], closed: set[date]
) -> float | None:
    """Sales of the window against what its weekdays sell on ordinary days, in percent."""
    actual = expected = 0.0
    for day in window:
        if day in closed or day.weekday() not in expected_by_weekday:
            continue
        actual += sales.get(day, 0.0)
        expected += expected_by_weekday[day.weekday()]
    return round(100 * (actual - expected) / expected, 1) if expected else None
