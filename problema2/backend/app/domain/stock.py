"""Stock rules: the stock history rebuilt from movements, the daily demand and the stock status.

Stock is known only as the current level per store and product. Its history is rebuilt day by day
from deliveries, initial stock and transfers minus sales; returns come back as negative sales.
"""

import statistics
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta

SHORT_WINDOW_DAYS = 28
LONG_WINDOW_DAYS = 90
SHORT_WEIGHT = 0.6  # the last 28 days weigh 60%, the last 90 days 40%
SAFETY_DAYS = 3
CYCLE_LOOKBACK_DAYS = 182  # delivery cycle from the last six months of deliveries
DEFAULT_CYCLE_DAYS = 14.0  # when a store has no repeated deliveries at all

STATUSES = ("lipsa", "putin", "bine", "mult")

OpenDay = Callable[[date], bool]


def days_between(first: date, last: date) -> list[date]:
    return [first + timedelta(days=offset) for offset in range((last - first).days + 1)]


def closing_stock(movements: dict[date, int], first_day: date, last_day: date) -> dict[date, int]:
    """Stock at the end of every day, starting from zero before the first movement."""
    level = 0
    history: dict[date, int] = {}
    for day in days_between(first_day, last_day):
        level += movements.get(day, 0)
        history[day] = level
    return history


def is_out_of_stock(day: date, history: dict[date, int], sales: dict[date, int]) -> bool:
    """A day that opened with no stock and sold nothing. A day that sold something had stock."""
    opening = history.get(day - timedelta(days=1), 0)
    return opening <= 0 and sales.get(day, 0) <= 0


@dataclass(frozen=True)
class WindowDemand:
    per_day: float
    out_of_stock_days: int


def window_demand(
    window: Iterable[date],
    history: dict[date, int],
    sales: dict[date, int],
    is_open: OpenDay,
    open_share: float,
) -> WindowDemand:
    """Units sold per day while the product was in stock, over the open days of a window.

    `open_share` scales a per-open-day rate to a per-calendar-day rate (6/7 for a store closed on Sundays),
    so days of cover count calendar days.
    """
    selling_days = 0
    out_days = 0
    units = 0
    for day in window:
        if not is_open(day):
            continue
        if is_out_of_stock(day, history, sales):
            out_days += 1
            continue
        selling_days += 1
        units += sales.get(day, 0)
    per_day = max(0.0, units / selling_days * open_share) if selling_days else 0.0
    return WindowDemand(per_day, out_days)


def blended_rate(short: float, long: float) -> float:
    return SHORT_WEIGHT * short + (1 - SHORT_WEIGHT) * long


def delivery_cycle(delivery_days: list[date], as_of: date) -> float | None:
    """Median number of days between two deliveries in the last six months; None with fewer than two."""
    since = as_of - timedelta(days=CYCLE_LOOKBACK_DAYS)
    gaps = [
        (later - earlier).days
        for earlier, later in zip(delivery_days, delivery_days[1:], strict=False)
        if later >= since
    ]
    return statistics.median(gaps) if gaps else None


@dataclass(frozen=True)
class StockAssessment:
    status: str  # one of STATUSES, or 'fara_cerere' when there is neither stock nor demand
    demand_per_day: float
    recommended: float
    cover_days: float | None


def assess(
    stock: int, rate: float, season_index: float, cycle_days: float, safety_days: int = SAFETY_DAYS
) -> StockAssessment:
    """Status of one product in one store.

    lipsa: no stock while there is demand; putin: below the safety stock; mult: above twice the
    recommended stock, or stock without demand; bine otherwise.
    """
    demand = rate * season_index
    recommended = demand * (cycle_days + safety_days)
    cover = stock / demand if demand > 0 else None
    if demand <= 0:
        status = "mult" if stock > 0 else "fara_cerere"
    elif stock <= 0:
        status = "lipsa"
    elif stock < demand * safety_days:
        status = "putin"
    elif stock > 2 * recommended:
        status = "mult"
    else:
        status = "bine"
    return StockAssessment(status, demand, recommended, cover)
