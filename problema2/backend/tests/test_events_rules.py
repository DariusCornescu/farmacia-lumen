from datetime import date, timedelta

import pytest

from app.domain import events as rules

CHRISTMAS = rules.Event("Crăciun", date(2025, 12, 25), "sărbătoare")
FIRST, LAST = date(2025, 5, 1), date(2026, 10, 31)


def test_windows_are_two_weeks_on_each_side_cut_to_the_data():
    before, after = rules.windows(CHRISTMAS, FIRST, LAST)
    assert (before[0], before[-1]) == (date(2025, 12, 11), date(2025, 12, 24))
    assert (after[0], after[-1]) == (date(2025, 12, 25), date(2026, 1, 7))
    early = rules.Event("devreme", date(2025, 5, 10), "sărbătoare")
    assert rules.windows(early, FIRST, LAST)[0][0] == FIRST


def test_baseline_is_weeks_three_to_six_around_the_event_without_busy_or_closed_days():
    days = rules.baseline_days(CHRISTMAS, busy=set(), closed=set(), first_day=FIRST, last_day=LAST)
    assert len(days) == 56
    assert min(days) == CHRISTMAS.day - timedelta(days=14 + 28)
    assert max(days) == CHRISTMAS.day + timedelta(days=14 + 27)
    busy = {CHRISTMAS.day + timedelta(days=14)}
    closed = {CHRISTMAS.day - timedelta(days=15)}
    fewer = rules.baseline_days(CHRISTMAS, busy=busy, closed=closed, first_day=FIRST, last_day=LAST)
    assert len(fewer) == 54 and not (busy | closed) & set(fewer)


def test_uplift_compares_each_day_with_the_same_weekday():
    monday, tuesday = date(2026, 3, 2), date(2026, 3, 3)
    sales = {
        monday: 100.0,
        tuesday: 50.0,
        monday + timedelta(days=7): 150.0,
        tuesday + timedelta(days=7): 50.0,
    }
    expected = rules.weekday_means(sales, [monday, tuesday])
    window = [monday + timedelta(days=7), tuesday + timedelta(days=7)]
    assert rules.uplift_pct(sales, window, expected, closed=set()) == pytest.approx(33.3)
    # A closed day counts neither as sold nor as expected.
    assert rules.uplift_pct(sales, window, expected, closed={window[1]}) == pytest.approx(50.0)
    assert rules.uplift_pct(sales, window, {}, closed=set()) is None


def test_event_days_cover_four_weeks_per_event():
    assert len(rules.event_days([CHRISTMAS])) == 28
