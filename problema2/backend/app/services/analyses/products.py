"""Products section: shelf prices per category, and profit and margin per category.

Shelf prices are national (the price table has no store column), so the price table is the same
at every level; profit and margin follow the scope and the period.
"""

import sqlite3
import statistics
from collections import defaultdict

from app.config import DATA_END, DATA_START
from app.domain.periods import Period
from app.domain.rules import pct, slugify
from app.domain.scope import Scope
from app.repositories.products import ProductPrice, product_prices
from app.repositories.sales import CategoryMonth, category_month_totals
from app.schemas import (
    CategoryMarginSeries,
    CategoryPrices,
    CategoryProfit,
    NamedRef,
    PriceBand,
    PricedProduct,
    ProductsAnalysis,
)
from app.services.common import period_info, scope_info

# Lower bound included, upper bound excluded; prices are in lei without VAT.
BANDS = (
    PriceBand(label="sub 25", low=0, high=25),
    PriceBand(label="25–50", low=25, high=50),
    PriceBand(label="50–100", low=50, high=100),
    PriceBand(label="100–200", low=100, high=200),
    PriceBand(label="peste 200", low=200, high=None),
)


def in_band(price: float, band: PriceBand) -> bool:
    return price >= band.low and (band.high is None or price < band.high)


def category_ref(name: str) -> NamedRef:
    return NamedRef(slug=slugify(name), name=name)


def category_prices(name: str, products: list[ProductPrice]) -> CategoryPrices:
    current = [product.current for product in products]
    median_now = statistics.median(current)
    median_first = statistics.median(product.first for product in products)
    by_price = sorted(products, key=lambda product: (product.current, product.name))
    return CategoryPrices(
        category=category_ref(name),
        bands=[
            [PricedProduct(name=p.name, price=p.current) for p in by_price if in_band(p.current, band)]
            for band in BANDS
        ],
        products=len(products),
        min_price=min(current),
        median_price=round(median_now, 2),
        max_price=max(current),
        median_change_pct=round(100 * (median_now / median_first - 1), 1) if median_first else None,
    )


def price_table(conn: sqlite3.Connection) -> list[CategoryPrices]:
    """One row per main category, in their usual order."""
    by_category: dict[tuple[int, str], list[ProductPrice]] = defaultdict(list)
    for product in product_prices(conn, DATA_START.isoformat()):
        by_category[(product.category_id, product.category)].append(product)
    return [category_prices(name, products) for (_id, name), products in sorted(by_category.items())]


def profit_and_margin(
    totals: list[CategoryMonth], months: tuple[str, ...]
) -> tuple[list[CategoryProfit], list[CategoryMarginSeries]]:
    """Profit per category over the period (largest first), and the margin of each month."""
    by_category: dict[tuple[int, str], dict[str, CategoryMonth]] = defaultdict(dict)
    for row in totals:
        by_category[(row.category_id, row.category)][row.month] = row

    profit = []
    margin = []
    for (_id, name), by_month in sorted(by_category.items()):
        revenue = sum(row.revenue for row in by_month.values())
        earned = sum(row.profit for row in by_month.values())
        profit.append(
            CategoryProfit(
                category=category_ref(name),
                revenue=round(revenue, 2),
                profit=round(earned, 2),
                margin_pct=pct(earned, revenue),
            )
        )
        values = [pct(by_month[m].profit, by_month[m].revenue) if m in by_month else None for m in months]
        margin.append(CategoryMarginSeries(category=category_ref(name), values=values))
    profit.sort(key=lambda row: -row.profit)
    return profit, margin


def products_analysis(conn: sqlite3.Connection, scope: Scope, period: Period) -> ProductsAnalysis:
    totals = category_month_totals(conn, scope.store_ids, period.months)
    profit, margin = profit_and_margin(totals, period.months)
    return ProductsAnalysis(
        scope=scope_info(scope),
        period=period_info(period),
        prices_as_of=DATA_END.isoformat(),
        prices_compared_with=DATA_START.isoformat(),
        bands=list(BANDS),
        prices=price_table(conn),
        profit=profit,
        months=list(period.months),
        margin=margin,
    )
