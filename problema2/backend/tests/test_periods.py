"""Period and business-rule unit tests."""

from datetime import date

import pytest

from app.domain.periods import all_months, resolve_period
from app.domain.rules import age_group, slugify, target_status
from app.domain.scope import Store


def make_store(opened: date, closed: date | None = None) -> Store:
    return Store(1, "s", "S", "City", "County", "county", None, None, None, None, None, opened, closed)


def test_data_covers_18_months():
    months = all_months()
    assert len(months) == 18
    assert (months[0], months[-1]) == ("2025-05", "2026-10")


def test_three_months_compare_with_the_same_months_last_year():
    period = resolve_period(3)
    assert period.months == ("2026-08", "2026-09", "2026-10")
    assert period.comparison_months == ("2025-08", "2025-09", "2025-10")


def test_six_months_compare_with_the_same_months_last_year():
    period = resolve_period(6)
    assert period.months[0] == "2026-05"
    assert period.comparison_months == ("2025-05", "2025-06", "2025-07", "2025-08", "2025-09", "2025-10")


def test_eighteen_months_have_no_comparison():
    period = resolve_period(18)
    assert len(period.months) == 18
    assert period.comparison_months is None


def test_unknown_period_length_is_rejected():
    with pytest.raises(ValueError):
        resolve_period(12)


def test_closed_store_is_comparable_only_while_open():
    deva = make_store(date(2018, 8, 6), closed=date(2026, 6, 30))
    assert deva.is_comparable_in("2026-06")
    assert not deva.is_comparable_in("2026-07")
    assert deva.status == "closed"


def test_new_store_has_no_comparable_month():
    marasti = make_store(date(2026, 3, 16))
    assert marasti.is_open_in("2026-03")
    assert not marasti.is_open_in("2026-02")
    assert not any(marasti.is_comparable_in(month) for month in all_months())
    assert marasti.status == "new"


@pytest.mark.parametrize(
    ("year", "expected"),
    [
        (1900, None),
        (2008, None),
        (2007, "18–24"),
        (1992, "25–34"),
        (1961, "65+"),
        (1930, "65+"),
    ],
)
def test_age_group_treats_placeholder_years_as_unknown(year, expected):
    assert age_group(year) == expected


@pytest.mark.parametrize(
    ("pct", "expected"), [(100.0, "met"), (99.9, "near"), (90.0, "near"), (89.9, "below"), (None, "no_data")]
)
def test_target_status_thresholds(pct, expected):
    assert target_status(pct) == expected


def test_slugify_strips_romanian_diacritics():
    assert slugify("Cluj Mărăști") == "cluj-marasti"
    assert slugify("Mamă și copil") == "mama-si-copil"
