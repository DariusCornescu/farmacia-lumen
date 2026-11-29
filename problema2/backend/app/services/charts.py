"""Charts page: monthly series, category breakdown, target attainment and top products.

Monthly series only cover the selected period, so a 3-month period returns exactly 3 points.
"""

import sqlite3

from app.domain.periods import Period
from app.domain.rules import pct, slugify
from app.domain.scope import Scope
from app.repositories import sales as sales_repo
from app.repositories.products import Category
from app.repositories.targets import monthly_targets
from app.schemas import (
    AttainmentChart,
    AttainmentRow,
    CategoryBreakdown,
    CategoryShare,
    ChartSeries,
    Metric,
    MonthValue,
    ProductRow,
    RevenueMonth,
    RevenueSeries,
    TopProducts,
)
from app.services.common import category_ref, period_info, scope_info
from app.services.kpis import FactTable, target_progress


def load_facts(conn: sqlite3.Connection, category: Category | None) -> FactTable:
    return FactTable(sales_repo.store_month_facts(conn, category.id if category else None))


def revenue_monthly(
    conn: sqlite3.Connection, scope: Scope, period: Period, category: Category | None
) -> RevenueSeries:
    """Revenue per month with the target line. Targets are not split by category, so a category hides them."""
    facts = load_facts(conn, category)
    targets = monthly_targets(conn)
    points = []
    for month in period.months:
        month_targets = [targets[(sid, month)] for sid in scope.store_ids if (sid, month) in targets]
        show_target = category is None and month_targets
        points.append(
            RevenueMonth(
                month=month,
                revenue=round(facts.total("revenue", scope.store_ids, [month]), 2),
                target=round(sum(month_targets), 2) if show_target else None,
            )
        )
    return RevenueSeries(
        scope=scope_info(scope), period=period_info(period), category=category_ref(category), points=points
    )


def monthly_series(
    conn: sqlite3.Connection, scope: Scope, period: Period, category: Category | None, kind: str
) -> ChartSeries:
    """One value per month. `kind` is 'margin', 'receipts', 'basket' or 'units'."""
    facts = load_facts(conn, category)
    points = []
    for month in period.months:
        revenue = facts.total("revenue", scope.store_ids, [month])
        receipts = facts.total("receipts", scope.store_ids, [month])
        if kind == "margin":
            value = pct(facts.total("profit", scope.store_ids, [month]), revenue)
        elif kind == "receipts":
            value = receipts
        elif kind == "basket":
            value = round(revenue / receipts, 2) if receipts else None
        else:
            value = facts.total("units", scope.store_ids, [month])
        points.append(MonthValue(month=month, value=value))
    return ChartSeries(
        scope=scope_info(scope), period=period_info(period), category=category_ref(category), points=points
    )


def category_breakdown(
    conn: sqlite3.Connection, scope: Scope, period: Period, category: Category | None, metric: Metric
) -> CategoryBreakdown:
    """Main categories, or the subcategories of the selected category, sorted by the metric."""
    totals = sales_repo.category_totals(
        conn, scope.store_ids, period.months, category.id if category else None
    )
    whole = sum(getattr(total, metric) for total in totals)
    rows = [
        CategoryShare(
            slug=slugify(total.name),
            name=total.name,
            revenue=round(total.revenue, 2),
            units=total.units,
            share_pct=pct(getattr(total, metric), whole),
        )
        for total in sorted(totals, key=lambda t: -getattr(t, metric))
    ]
    return CategoryBreakdown(
        scope=scope_info(scope),
        period=period_info(period),
        category=category_ref(category),
        metric=metric,
        level="subcategory" if category else "category",
        rows=rows,
    )


def target_attainment(conn: sqlite3.Connection, scope: Scope, period: Period) -> AttainmentChart:
    """Attainment per store; for a single store it becomes attainment per month."""
    facts = FactTable(sales_repo.store_month_facts(conn))
    targets = monthly_targets(conn)
    if len(scope.stores) == 1:
        store = scope.stores[0]
        steps = [(month, month, target_progress([store], [month], facts, targets)) for month in period.months]
        mode = "by_month"
    else:
        steps = [(s.slug, s.name, target_progress([s], period.months, facts, targets)) for s in scope.stores]
        steps.sort(key=lambda step: -(step[2].attainment_pct or 0))
        mode = "by_store"
    rows = [
        AttainmentRow(
            key=key,
            label=label,
            attainment_pct=progress.attainment_pct,
            status=progress.status,
            revenue=progress.revenue,
            target=progress.target,
        )
        for key, label, progress in steps
        if progress.target > 0
    ]
    return AttainmentChart(mode=mode, rows=rows, scope=scope_info(scope), period=period_info(period))


def top_products(
    conn: sqlite3.Connection,
    scope: Scope,
    period: Period,
    category: Category | None,
    metric: Metric,
    limit: int,
) -> TopProducts:
    totals = sales_repo.product_totals(
        conn, scope.store_ids, period.months, category.id if category else None
    )
    best = sorted(totals, key=lambda t: -getattr(t, metric))[:limit]
    rows = [
        ProductRow(id=t.id, name=t.name, category=t.category, revenue=round(t.revenue, 2), units=t.units)
        for t in best
    ]
    return TopProducts(
        scope=scope_info(scope),
        period=period_info(period),
        category=category_ref(category),
        metric=metric,
        rows=rows,
    )
