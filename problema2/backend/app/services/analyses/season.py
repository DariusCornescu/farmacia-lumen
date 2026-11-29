"""Season section: revenue per category month by month, and sales around holidays and the start of school.

Events count when their day falls inside the period. Their ordinary days may lie outside it:
the comparison needs weeks 3 to 6 around the event, wherever they are in the data.
"""

import sqlite3
from collections import defaultdict
from datetime import date

from app.config import DATA_END, DATA_START
from app.domain import events as rules
from app.domain.periods import Period, month_key
from app.domain.rules import slugify
from app.domain.scope import Scope
from app.repositories import season as season_repo
from app.repositories.products import main_categories
from app.repositories.sales import category_month_totals
from app.schemas import CategoryRevenueSeries, EventUplift, NamedRef, SeasonAnalysis, SeasonMarker
from app.services.common import period_info, scope_info

TOTAL = "total"


def event_month(event: rules.Event) -> str:
    return month_key(event.day.year, event.day.month)


def uplifts(
    sales_by_key: dict[str, rules.DailySales],
    keys: list[str],
    window: list[date],
    baseline: list[date],
    closed: set[date],
) -> list[float | None]:
    """Uplift of the window for every key: the total first, then each category."""
    values = []
    for key in keys:
        sales = sales_by_key.get(key, {})
        values.append(rules.uplift_pct(sales, window, rules.weekday_means(sales, baseline), closed))
    return values


def event_uplift(
    event: rules.Event,
    sales_by_key: dict[str, rules.DailySales],
    keys: list[str],
    closed: set[date],
    offers: list[season_repo.Offer],
) -> EventUplift:
    before, after = rules.windows(event, DATA_START, DATA_END)
    own = set(before) | set(after)
    busy = rules.event_days(rules.EVENTS) - own
    baseline = rules.baseline_days(event, busy, closed, DATA_START, DATA_END)
    first, last = (before or after)[0], after[-1]
    return EventUplift(
        name=event.name,
        date=event.day.isoformat(),
        kind=event.kind,
        baseline_days=len(baseline),
        offers=[offer.name for offer in offers if offer.start <= last and offer.end >= first],
        before=uplifts(sales_by_key, keys, before, baseline, closed),
        after=uplifts(sales_by_key, keys, after, baseline, closed),
    )


def season_analysis(conn: sqlite3.Connection, scope: Scope, period: Period) -> SeasonAnalysis:
    categories = main_categories(conn)
    keys = [TOTAL, *(category.name for category in categories)]

    sales_by_key: dict[str, rules.DailySales] = defaultdict(dict)
    for row in season_repo.daily_category_revenue(conn, scope.store_ids):
        sales_by_key[row.category][row.day] = row.revenue
        sales_by_key[TOTAL][row.day] = sales_by_key[TOTAL].get(row.day, 0.0) + row.revenue
    closed = season_repo.network_closed_days(conn, DATA_START, DATA_END)
    offers = season_repo.campaigns(conn)

    in_period = [event for event in rules.EVENTS if event_month(event) in period.months]
    in_period.sort(key=lambda event: event.day)

    by_category: dict[str, dict[str, float]] = defaultdict(dict)
    for row in category_month_totals(conn, scope.store_ids, period.months):
        by_category[row.category][row.month] = round(row.revenue, 2)

    return SeasonAnalysis(
        scope=scope_info(scope),
        period=period_info(period),
        window_days=rules.WINDOW_DAYS,
        columns=keys,
        events=[event_uplift(event, sales_by_key, keys, closed, offers) for event in in_period],
        months=list(period.months),
        revenue=[
            CategoryRevenueSeries(
                category=NamedRef(slug=slugify(category.name), name=category.name),
                values=[by_category[category.name].get(month) for month in period.months],
            )
            for category in categories
        ],
        markers=[SeasonMarker(month=event_month(event), name=event.name) for event in in_period],
    )
