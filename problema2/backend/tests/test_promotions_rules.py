from datetime import date, timedelta

import pytest

from app.domain import promotions as rules
from app.domain.promotions import DayFigures

START = date(2025, 11, 21)


def test_baseline_is_the_four_weeks_before_without_closed_or_busy_days():
    days = rules.baseline_days(START, busy=set(), closed=set(), first_day=date(2025, 5, 1))
    assert len(days) == 28
    assert (min(days), max(days)) == (START - timedelta(days=28), START - timedelta(days=1))
    fewer = rules.baseline_days(
        START,
        busy={START - timedelta(days=1)},
        closed={START - timedelta(days=2)},
        first_day=date(2025, 5, 1),
    )
    assert len(fewer) == 26
    early = rules.baseline_days(date(2025, 5, 10), busy=set(), closed=set(), first_day=date(2025, 5, 1))
    assert min(early) == date(2025, 5, 1)


def test_campaign_days_are_compared_with_the_same_weekday():
    monday = date(2025, 11, 3)
    sales = {
        monday: DayFigures(units=2, revenue=100, profit=30),
        monday + timedelta(days=7): DayFigures(units=4, revenue=200, profit=60),
        monday + timedelta(days=14): DayFigures(units=9, revenue=360, profit=36),
    }
    means = rules.weekday_means(sales, [monday, monday + timedelta(days=7)])
    comparison = rules.compare(sales, [monday + timedelta(days=14)], means, closed=set())
    assert comparison.expected == DayFigures(units=3, revenue=150, profit=45)
    assert comparison.actual == DayFigures(units=9, revenue=360, profit=36)
    # A campaign day on a weekday with no ordinary day to compare with is left out.
    assert rules.compare(sales, [monday + timedelta(days=15)], means, closed=set()).expected == DayFigures()


def test_change_in_percent():
    assert rules.change_pct(150, 100) == 50.0
    assert rules.change_pct(80, 100) == -20.0
    assert rules.change_pct(10, 0) is None
    assert rules.change_pct(10, -5) is None


def test_weekday_means_count_days_without_sales_as_zero():
    monday = date(2025, 11, 3)
    means = rules.weekday_means({monday: DayFigures(units=4)}, [monday, monday + timedelta(days=7)])
    assert means[0].units == pytest.approx(2)
