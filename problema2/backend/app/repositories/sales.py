"""Sales and receipt figures, read from the aggregate tables. All values are net of returns."""

import sqlite3
from dataclasses import dataclass

from app.db import placeholders


@dataclass(frozen=True)
class StoreMonthFact:
    store_id: int
    month: str
    revenue: float
    profit: float
    units: int
    receipts: int


@dataclass(frozen=True)
class CategoryTotal:
    id: int
    name: str
    revenue: float
    units: int


@dataclass(frozen=True)
class ProductTotal:
    id: int
    name: str
    category: str
    revenue: float
    units: int


def store_month_facts(conn: sqlite3.Connection, category_id: int | None = None) -> list[StoreMonthFact]:
    """One fact per store and month. With a category, only that main category's lines and receipts."""
    if category_id is None:
        sales = conn.execute(
            "SELECT store_id, month, SUM(revenue), SUM(profit), SUM(units) FROM agg_sales GROUP BY 1, 2"
        ).fetchall()
        receipts = conn.execute(
            "SELECT store_id, month, SUM(receipts) FROM agg_receipts GROUP BY 1, 2"
        ).fetchall()
    else:
        sales = conn.execute(
            """SELECT s.store_id, s.month, SUM(s.revenue), SUM(s.profit), SUM(s.units)
               FROM agg_sales s JOIN v_product_category pc ON pc.product_id = s.product_id
               WHERE pc.category_id = ? GROUP BY 1, 2""",
            (category_id,),
        ).fetchall()
        receipts = conn.execute(
            """SELECT store_id, month, SUM(receipts) FROM agg_receipts_category
               WHERE category_id = ? GROUP BY 1, 2""",
            (category_id,),
        ).fetchall()
    receipts_by_key = {(store_id, month): count for store_id, month, count in receipts}
    return [
        StoreMonthFact(store_id, month, revenue, profit, units, receipts_by_key.get((store_id, month), 0))
        for store_id, month, revenue, profit, units in sales
    ]


def card_receipt_counts(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> tuple[int, int]:
    """(receipts with a loyalty card, all receipts)."""
    row = conn.execute(
        f"""SELECT COALESCE(SUM(CASE WHEN has_card THEN receipts ELSE 0 END), 0), COALESCE(SUM(receipts), 0)
            FROM agg_receipts
            WHERE store_id IN ({placeholders(store_ids)}) AND month IN ({placeholders(months)})""",
        (*store_ids, *months),
    ).fetchone()
    return row[0], row[1]


def category_totals(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...], parent_id: int | None
) -> list[CategoryTotal]:
    """Totals per main category, or per subcategory of `parent_id` when one is given."""
    group_id, group_name = (
        ("pc.category_id", "pc.category") if parent_id is None else ("pc.subcategory_id", "pc.subcategory")
    )
    parent_filter = "" if parent_id is None else "AND pc.category_id = ?"
    params = (*store_ids, *months) if parent_id is None else (*store_ids, *months, parent_id)
    rows = conn.execute(
        f"""SELECT {group_id}, {group_name}, SUM(s.revenue), SUM(s.units)
            FROM agg_sales s JOIN v_product_category pc ON pc.product_id = s.product_id
            WHERE s.store_id IN ({placeholders(store_ids)}) AND s.month IN ({placeholders(months)})
                  {parent_filter}
            GROUP BY 1, 2""",
        params,
    ).fetchall()
    return [CategoryTotal(*row) for row in rows]


def product_totals(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...], category_id: int | None
) -> list[ProductTotal]:
    category_filter = "" if category_id is None else "AND pc.category_id = ?"
    params = (*store_ids, *months) if category_id is None else (*store_ids, *months, category_id)
    rows = conn.execute(
        f"""SELECT pc.product_id, pc.product_name, pc.category, SUM(s.revenue), SUM(s.units)
            FROM agg_sales s JOIN v_product_category pc ON pc.product_id = s.product_id
            WHERE s.store_id IN ({placeholders(store_ids)}) AND s.month IN ({placeholders(months)})
                  {category_filter}
            GROUP BY 1, 2, 3""",
        params,
    ).fetchall()
    return [ProductTotal(*row) for row in rows]


@dataclass(frozen=True)
class ProductProfit:
    id: int
    name: str
    category: str
    revenue: float
    units: int
    profit: float


def product_profit_totals(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> list[ProductProfit]:
    """Net revenue, units and profit per product sold in the stores and months."""
    rows = conn.execute(
        f"""SELECT pc.product_id, pc.product_name, pc.category,
                   SUM(s.revenue), SUM(s.units), SUM(s.profit)
            FROM agg_sales s JOIN v_product_category pc ON pc.product_id = s.product_id
            WHERE s.store_id IN ({placeholders(store_ids)}) AND s.month IN ({placeholders(months)})
            GROUP BY 1, 2, 3""",
        (*store_ids, *months),
    ).fetchall()
    return [ProductProfit(*row) for row in rows]


def catalog_products(conn: sqlite3.Connection) -> list[tuple[int, str]]:
    """Every active product in the catalog, with its id and name."""
    return [
        (row[0], row[1])
        for row in conn.execute(
            "SELECT pc.product_id, pc.product_name FROM v_product_category pc "
            "JOIN produse p ON p.id = pc.product_id WHERE p.activ = 1"
        )
    ]


@dataclass(frozen=True)
class CategoryMonth:
    category_id: int
    category: str
    month: str
    revenue: float
    profit: float


def category_month_totals(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> list[CategoryMonth]:
    """Revenue and profit per main category and month."""
    rows = conn.execute(
        f"""SELECT pc.category_id, pc.category, s.month, SUM(s.revenue), SUM(s.profit)
            FROM agg_sales s JOIN v_product_category pc ON pc.product_id = s.product_id
            WHERE s.store_id IN ({placeholders(store_ids)}) AND s.month IN ({placeholders(months)})
            GROUP BY 1, 2, 3""",
        (*store_ids, *months),
    ).fetchall()
    return [CategoryMonth(*row) for row in rows]
