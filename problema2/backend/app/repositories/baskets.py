"""What receipts hold: single-item receipts and products bought together, from the basket aggregates."""

import sqlite3
from dataclasses import dataclass

from app.db import placeholders


@dataclass(frozen=True)
class ReceiptSizes:
    receipts: int
    single: int
    value: float
    single_value: float


@dataclass(frozen=True)
class SubcategoryAlone:
    subcategory: str
    receipts: int
    single_receipts: int


@dataclass(frozen=True)
class ProductPair:
    a: str
    b: str
    together: int
    a_baskets: int
    b_baskets: int


def receipt_sizes(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> ReceiptSizes:
    """Receipts with one sale line against all receipts, with their total value."""
    row = conn.execute(
        f"""SELECT COALESCE(SUM(receipts), 0), COALESCE(SUM(single), 0),
                   COALESCE(SUM(value), 0), COALESCE(SUM(single_value), 0)
            FROM agg_basket_receipts
            WHERE store_id IN ({placeholders(store_ids)}) AND month IN ({placeholders(months)})""",
        (*store_ids, *months),
    ).fetchone()
    return ReceiptSizes(*row)


def subcategories_alone(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> list[SubcategoryAlone]:
    """Per subcategory: receipts that hold it, and receipts where it is the only line."""
    rows = conn.execute(
        f"""SELECT subcategory, SUM(receipts), SUM(single_receipts)
            FROM agg_basket_subcategory
            WHERE store_id IN ({placeholders(store_ids)}) AND month IN ({placeholders(months)})
            GROUP BY 1""",
        (*store_ids, *months),
    ).fetchall()
    return [SubcategoryAlone(*row) for row in rows]


def product_pairs(
    conn: sqlite3.Connection, months: tuple[str, ...], min_together: int
) -> tuple[int, list[ProductPair]]:
    """Whole network: receipts with two or more different products, and every pair of products found
    together in at least `min_together` of them, with how many of those receipts hold each product."""
    month_list = placeholders(months)
    baskets = conn.execute(
        f"SELECT COALESCE(SUM(baskets), 0) FROM agg_basket_months WHERE month IN ({month_list})", months
    ).fetchone()[0]
    rows = conn.execute(
        f"""WITH together AS (SELECT product_a, product_b, SUM(together) AS n FROM agg_basket_pairs
                              WHERE month IN ({month_list}) GROUP BY 1, 2 HAVING SUM(together) >= ?),
                 single AS (SELECT product_id, SUM(baskets) AS n FROM agg_basket_products
                            WHERE month IN ({month_list}) GROUP BY 1)
            SELECT pa.nume, pb.nume, t.n, sa.n, sb.n
            FROM together t
            JOIN single sa ON sa.product_id = t.product_a JOIN single sb ON sb.product_id = t.product_b
            JOIN produse pa ON pa.id = t.product_a JOIN produse pb ON pb.id = t.product_b""",
        (*months, min_together, *months),
    ).fetchall()
    return baskets, [ProductPair(*row) for row in rows]
