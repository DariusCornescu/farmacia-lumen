"""Stock tables built by scripts/stock_tables.py."""

import sqlite3
from dataclasses import dataclass

from app.db import placeholders


@dataclass(frozen=True)
class StockSnapshotRow:
    store_id: int
    product_id: int
    product: str
    subcategory: str
    stock: int
    rate: float
    season_index: float
    cycle_days: float
    cycle_is_store_median: bool


@dataclass(frozen=True)
class OutOfStockDays:
    open_days: int
    out_days: int


def snapshot_rows(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], category_id: int | None = None
) -> list[StockSnapshotRow]:
    """Stock at the end of the data for active products in the given stores (open stores only)."""
    if not store_ids:
        return []
    sql = f"""SELECT s.store_id, s.product_id, pc.product_name, pc.subcategory, s.stock, s.rate,
                     s.season_index, s.cycle_days, s.cycle_is_store_median
              FROM agg_stock_snapshot s
              JOIN v_product_category pc ON pc.product_id = s.product_id
              JOIN produse p ON p.id = s.product_id
              WHERE p.activ = 1 AND s.store_id IN ({placeholders(store_ids)})"""
    params: list = list(store_ids)
    if category_id is not None:
        sql += " AND pc.category_id = ?"
        params.append(category_id)
    return [
        StockSnapshotRow(
            store_id=row["store_id"],
            product_id=row["product_id"],
            product=row["product_name"],
            subcategory=row["subcategory"],
            stock=row["stock"],
            rate=row["rate"],
            season_index=row["season_index"],
            cycle_days=row["cycle_days"],
            cycle_is_store_median=bool(row["cycle_is_store_median"]),
        )
        for row in conn.execute(sql, params)
    ]


def out_of_stock_by_product(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> dict[tuple[int, int], OutOfStockDays]:
    """Open days and days out of stock per store and active product over the months."""
    if not store_ids or not months:
        return {}
    rows = conn.execute(
        f"""SELECT m.store_id, m.product_id, SUM(m.open_days) AS open_days, SUM(m.out_days) AS out_days
            FROM agg_stock_month m JOIN produse p ON p.id = m.product_id
            WHERE p.activ = 1 AND m.store_id IN ({placeholders(store_ids)})
              AND m.month IN ({placeholders(months)})
            GROUP BY 1, 2""",
        [*store_ids, *months],
    )
    return {
        (row["store_id"], row["product_id"]): OutOfStockDays(row["open_days"], row["out_days"])
        for row in rows
    }
