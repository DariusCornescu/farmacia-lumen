"""The ends of the product rankings, so the assistant can answer product-level questions.

The pages show margin per category and the ten best sellers. Questions such as "which product
has the best margin but sells worst" need product-level figures, but the full list of 180
products would blow the input cap. This module sends the few products at each end of each
ranking instead, computed from the same aggregate table as the pages. Nothing in it is per
receipt or per customer.
"""

import sqlite3
from statistics import median

from app.domain.periods import Period
from app.domain.scope import Scope
from app.repositories import sales as sales_repo
from app.repositories.sales import ProductProfit
from app.schemas import ProductExtremes, ProductFigures

PER_LIST = 5


def margin_pct(product: ProductProfit) -> float | None:
    if product.revenue <= 0:
        return None
    return product.profit / product.revenue * 100


def figures(product: ProductProfit) -> ProductFigures:
    margin = margin_pct(product)
    return ProductFigures(
        name=product.name,
        category=product.category,
        revenue=round(product.revenue, 2),
        units=product.units,
        profit=round(product.profit, 2),
        margin_pct=round(margin, 1) if margin is not None else None,
    )


def product_extremes(
    conn: sqlite3.Connection, scope: Scope, period: Period, per_list: int = PER_LIST
) -> ProductExtremes:
    """The best and worst few products by margin and by revenue, and the overlap of the two."""
    sold = sales_repo.product_profit_totals(conn, scope.store_ids, period.months)
    # Ties broken by name, so the lists do not change between calls.
    by_revenue = sorted(sold, key=lambda p: (-p.revenue, p.name))
    # Net revenue at or below zero (returns only) has no meaningful margin.
    priced = [p for p in sold if p.revenue > 0]
    by_margin = sorted(priced, key=lambda p: (-(margin_pct(p) or 0.0), p.name))

    high_margin_low_sales: list[ProductProfit] = []
    if priced:
        revenues = sorted(p.revenue for p in priced)
        bottom_quarter = revenues[(len(revenues) - 1) // 4]
        middle_margin = median(margin_pct(p) or 0.0 for p in priced)
        high_margin_low_sales = [
            p for p in by_margin if (margin_pct(p) or 0.0) >= middle_margin and p.revenue <= bottom_quarter
        ]

    sold_ids = {p.id for p in sold}
    catalog = sales_repo.catalog_products(conn)
    not_sold = sorted(name for product_id, name in catalog if product_id not in sold_ids)

    return ProductExtremes(
        catalog_products=len(catalog),
        products_sold=len(sold),
        per_list=per_list,
        highest_margin=[figures(p) for p in by_margin[:per_list]],
        lowest_margin=[figures(p) for p in reversed(by_margin[-per_list:])],
        best_sellers=[figures(p) for p in by_revenue[:per_list]],
        weakest_sellers=[figures(p) for p in reversed(by_revenue[-per_list:])],
        high_margin_low_sales=[figures(p) for p in high_margin_low_sales[:per_list]],
        not_sold=not_sold[:per_list],
    )
