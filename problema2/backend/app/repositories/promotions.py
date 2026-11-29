"""Campaigns, their products, and the daily sales of the products ever on a campaign."""

import sqlite3
from dataclasses import dataclass
from datetime import date

from app.db import placeholders
from app.domain.promotions import DayFigures
from app.domain.rules import TEST_OFFER_ID


@dataclass(frozen=True)
class Campaign:
    id: int
    name: str
    kind: str  # 'procent', 'suma' or '2+1'
    value: float
    start: date
    end: date
    product_ids: tuple[int, ...]


def campaigns(conn: sqlite3.Connection) -> list[Campaign]:
    """Every campaign except the test offer, oldest first, with its products."""
    products: dict[int, list[int]] = {}
    for offer_id, product_id in conn.execute("SELECT id_oferta, id_produs FROM oferte_produse"):
        products.setdefault(offer_id, []).append(product_id)
    rows = conn.execute(
        "SELECT id, nume, tip, valoare, inceput, sfarsit FROM oferte WHERE id <> ? ORDER BY inceput",
        (TEST_OFFER_ID,),
    ).fetchall()
    return [
        Campaign(
            id=row[0],
            name=row[1],
            kind=row[2],
            value=row[3],
            start=date.fromisoformat(row[4]),
            end=date.fromisoformat(row[5]),
            product_ids=tuple(sorted(products.get(row[0], []))),
        )
        for row in rows
    ]


def daily_sales(
    conn: sqlite3.Connection,
    store_ids: tuple[int, ...],
    product_ids: tuple[int, ...],
    first_day: date,
    last_day: date,
) -> dict[date, DayFigures]:
    """Net units, revenue and profit per day for the products in the stores."""
    if not store_ids or not product_ids:
        return {}
    rows = conn.execute(
        f"""SELECT day, SUM(units), SUM(revenue), SUM(profit) FROM agg_offer_products_daily
            WHERE store_id IN ({placeholders(store_ids)}) AND product_id IN ({placeholders(product_ids)})
              AND day BETWEEN ? AND ?
            GROUP BY day""",
        (*store_ids, *product_ids, first_day.isoformat(), last_day.isoformat()),
    ).fetchall()
    return {
        date.fromisoformat(day): DayFigures(units, revenue, profit) for day, units, revenue, profit in rows
    }
