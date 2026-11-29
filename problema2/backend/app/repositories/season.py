"""Daily sales per category and the campaigns, for the season section."""

import sqlite3
from dataclasses import dataclass
from datetime import date

from app.db import placeholders
from app.domain.events import days_between
from app.domain.rules import TEST_OFFER_ID


@dataclass(frozen=True)
class DailyCategoryRevenue:
    day: date
    category: str
    revenue: float


@dataclass(frozen=True)
class Offer:
    name: str
    start: date
    end: date


def daily_category_revenue(
    conn: sqlite3.Connection, store_ids: tuple[int, ...]
) -> list[DailyCategoryRevenue]:
    """Net revenue per day and main category over the whole data, for the given stores."""
    rows = conn.execute(
        f"""SELECT d.day, pc.category, SUM(d.revenue)
            FROM agg_sales_daily d JOIN (SELECT DISTINCT category_id, category FROM v_product_category) pc
                 ON pc.category_id = d.category_id
            WHERE d.store_id IN ({placeholders(store_ids)})
            GROUP BY 1, 2""",
        store_ids,
    ).fetchall()
    return [
        DailyCategoryRevenue(date.fromisoformat(day), category, revenue) for day, category, revenue in rows
    ]


def network_closed_days(conn: sqlite3.Connection, first_day: date, last_day: date) -> set[date]:
    """Days with no sale anywhere in the network (public holidays)."""
    trading = {date.fromisoformat(row[0]) for row in conn.execute("SELECT DISTINCT day FROM agg_sales_daily")}
    return {day for day in days_between(first_day, last_day) if day not in trading}


def campaigns(conn: sqlite3.Connection) -> list[Offer]:
    """Every campaign except the test offer."""
    rows = conn.execute(
        "SELECT nume, inceput, sfarsit FROM oferte WHERE id <> ? ORDER BY inceput", (TEST_OFFER_ID,)
    ).fetchall()
    return [Offer(name, date.fromisoformat(start), date.fromisoformat(end)) for name, start, end in rows]
