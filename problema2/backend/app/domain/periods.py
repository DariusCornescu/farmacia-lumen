"""Reporting periods: the last 3, 6 or 18 months of data and what they are compared with."""

from dataclasses import dataclass
from datetime import date

from app.config import DATA_END, DATA_START, PERIOD_OPTIONS


def month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def all_months() -> tuple[str, ...]:
    """Every month in the data, oldest first, as 'YYYY-MM'."""
    months = []
    year, month = DATA_START.year, DATA_START.month
    while (year, month) <= (DATA_END.year, DATA_END.month):
        months.append(month_key(year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return tuple(months)


def year_before(month: str) -> str:
    return month_key(int(month[:4]) - 1, int(month[5:7]))


def month_bounds(month: str) -> tuple[date, date]:
    """First and last day of a 'YYYY-MM' month."""
    year, number = int(month[:4]), int(month[5:7])
    next_first = date(year + 1, 1, 1) if number == 12 else date(year, number + 1, 1)
    return date(year, number, 1), date.fromordinal(next_first.toordinal() - 1)


@dataclass(frozen=True)
class Period:
    length: int
    months: tuple[str, ...]
    # Same months one year earlier; None when the period is the full range and has nothing to compare with.
    comparison_months: tuple[str, ...] | None

    @property
    def has_comparison(self) -> bool:
        return self.comparison_months is not None


def resolve_period(length: int) -> Period:
    """The last `length` months of data. 3 and 6 compare with the same months a year earlier."""
    if length not in PERIOD_OPTIONS:
        raise ValueError(f"period must be one of {PERIOD_OPTIONS}")
    months = all_months()[-length:]
    available = set(all_months())
    comparison = tuple(year_before(m) for m in months)
    if not all(m in available for m in comparison):
        return Period(length, months, None)
    return Period(length, months, comparison)
