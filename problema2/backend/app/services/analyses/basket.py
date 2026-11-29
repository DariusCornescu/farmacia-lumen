"""Basket section: what is bought alone, and which products go together.

Single-item receipts follow the scope. Pairs are always counted on the whole network: one store
has too few receipts with the same two products to tell a real link from chance.
"""

import sqlite3

from app.domain.periods import Period
from app.domain.rules import pct
from app.domain.scope import Scope
from app.repositories import baskets as baskets_repo
from app.schemas import BasketAnalysis, ProductPairRow, ReceiptSizesInfo, SubcategoryAloneRow
from app.services.common import period_info, scope_info

MIN_TOGETHER = 30  # receipts a pair must share before its lift is shown
TOP_PAIRS = 10
TOP_SUBCATEGORIES = 10


def expected_together(pair: baskets_repo.ProductPair, baskets: int) -> float:
    """Receipts the two products would share if they were bought independently of each other."""
    return pair.a_baskets * pair.b_baskets / baskets


def linked_pairs(conn: sqlite3.Connection, months: tuple[str, ...]) -> tuple[int, list[ProductPairRow]]:
    """The pairs bought together most often compared with chance (lift above 1), strongest first."""
    baskets, pairs = baskets_repo.product_pairs(conn, months, MIN_TOGETHER)
    rows = []
    for pair in pairs:
        expected = expected_together(pair, baskets)
        rows.append(
            ProductPairRow(
                a=pair.a,
                b=pair.b,
                together=pair.together,
                expected=round(expected, 1),
                lift=round(pair.together / expected, 3),
            )
        )
    linked = sorted((row for row in rows if row.lift > 1), key=lambda row: (-row.lift, row.a, row.b))
    return baskets, linked[:TOP_PAIRS]


def receipts_info(sizes: baskets_repo.ReceiptSizes) -> ReceiptSizesInfo:
    multi = sizes.receipts - sizes.single
    return ReceiptSizesInfo(
        receipts=sizes.receipts,
        single=sizes.single,
        single_pct=pct(sizes.single, sizes.receipts),
        avg_value=round(sizes.value / sizes.receipts, 2) if sizes.receipts else 0.0,
        avg_single=round(sizes.single_value / sizes.single, 2) if sizes.single else 0.0,
        avg_multi=round((sizes.value - sizes.single_value) / multi, 2) if multi else 0.0,
    )


def basket_analysis(conn: sqlite3.Connection, scope: Scope, period: Period) -> BasketAnalysis:
    sizes = baskets_repo.receipt_sizes(conn, scope.store_ids, period.months)
    alone = sorted(
        baskets_repo.subcategories_alone(conn, scope.store_ids, period.months),
        key=lambda row: -row.single_receipts,
    )
    baskets, pairs = linked_pairs(conn, period.months)
    return BasketAnalysis(
        scope=scope_info(scope),
        period=period_info(period),
        receipts=receipts_info(sizes),
        subcategories=[
            SubcategoryAloneRow(
                subcategory=row.subcategory,
                receipts=row.receipts,
                single_receipts=row.single_receipts,
                alone_pct=pct(row.single_receipts, row.receipts),
            )
            for row in alone[:TOP_SUBCATEGORIES]
        ],
        pairs_scope="country",
        pair_baskets=baskets,
        pair_min_together=MIN_TOGETHER,
        pairs=pairs,
    )
