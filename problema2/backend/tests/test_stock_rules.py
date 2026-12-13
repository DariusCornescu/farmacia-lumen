from datetime import date, timedelta

import pytest

from app.domain import stock as rules

DAY = date(2026, 10, 1)


def every_day(_day: date) -> bool:
    return True


def test_closing_stock_adds_movements_day_by_day():
    history = rules.closing_stock({DAY: 10, DAY + timedelta(days=2): -4}, DAY, DAY + timedelta(days=3))
    assert list(history.values()) == [10, 10, 6, 6]


def test_a_day_is_out_of_stock_only_when_it_opened_empty_and_sold_nothing():
    history = {DAY: 0}
    next_day = DAY + timedelta(days=1)
    assert rules.is_out_of_stock(next_day, history, {})
    # A delivery that sells the same day means the product was there.
    assert not rules.is_out_of_stock(next_day, history, {next_day: 2})
    assert not rules.is_out_of_stock(next_day, {DAY: 3}, {})


def test_window_demand_skips_days_out_of_stock_and_closed_days():
    days = rules.days_between(DAY, DAY + timedelta(days=3))
    history = {DAY - timedelta(days=1): 5, DAY: 3, DAY + timedelta(days=1): 0, DAY + timedelta(days=2): 0}
    sales = {DAY: 2, DAY + timedelta(days=1): 3}
    demand = rules.window_demand(days, history, sales, every_day, 1.0)
    # Days 1 and 2 sold 5 units; days 3 and 4 opened empty and sold nothing.
    assert demand.per_day == pytest.approx(2.5)
    assert demand.out_of_stock_days == 2

    closed_last_day = rules.window_demand(days, history, sales, lambda d: d != days[-1], 6 / 7)
    assert closed_last_day.out_of_stock_days == 1
    assert closed_last_day.per_day == pytest.approx(2.5 * 6 / 7)


def test_blended_rate_weighs_the_last_four_weeks_more():
    assert rules.blended_rate(10, 0) == pytest.approx(6)


def test_delivery_cycle_is_the_median_gap_of_the_last_six_months():
    as_of = date(2026, 10, 31)
    deliveries = [as_of - timedelta(days=d) for d in (300, 42, 28, 14, 7, 0)]
    # The gap that ends 258 days ago is older than six months and is ignored.
    assert rules.delivery_cycle(deliveries, as_of) == 14
    assert rules.delivery_cycle([as_of], as_of) is None


@pytest.mark.parametrize(
    ("stock", "rate", "expected"),
    [
        (0, 1.0, "lipsa"),
        (2, 1.0, "putin"),  # under 3 safety days of demand
        (10, 1.0, "bine"),
        (50, 1.0, "mult"),  # over twice (14 + 3) days of demand
        (5, 0.0, "mult"),  # stock without demand
        (0, 0.0, "fara_cerere"),
    ],
)
def test_assess_status(stock, rate, expected):
    assert rules.assess(stock, rate, season_index=1.0, cycle_days=14).status == expected


def test_assess_uses_the_seasonal_demand_and_reports_days_of_cover():
    assessment = rules.assess(stock=20, rate=2.0, season_index=1.5, cycle_days=14)
    assert assessment.demand_per_day == pytest.approx(3.0)
    assert assessment.recommended == pytest.approx(3.0 * 17)
    assert assessment.cover_days == pytest.approx(20 / 3.0)


def test_cover_days_agrees_with_putin_threshold_under_seasonality():
    low = rules.assess(stock=10, rate=3.0, season_index=1.5, cycle_days=14)
    assert low.status == "putin"
    assert low.cover_days is not None and low.cover_days < rules.SAFETY_DAYS

    healthy = rules.assess(stock=10, rate=4.0, season_index=0.7, cycle_days=14)
    assert healthy.status == "bine"
    assert healthy.cover_days is not None and healthy.cover_days >= rules.SAFETY_DAYS


def test_window_demand_clamps_net_returns_to_zero():
    days = rules.days_between(DAY, DAY + timedelta(days=1))
    history = {DAY - timedelta(days=1): 5, DAY: 7, DAY + timedelta(days=1): 7}
    demand = rules.window_demand(days, history, {DAY: -2}, every_day, 1.0)
    assert demand.per_day == 0.0
