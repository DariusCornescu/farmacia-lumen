"""Stock section: days of cover and days out of stock per store, and the product list.

The stock status is the state at the end of the data and does not depend on the period;
the days out of stock follow the period.
"""

import math
import sqlite3
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass

from app.config import DATA_END
from app.domain import stock as rules
from app.domain.periods import Period, month_key
from app.domain.rules import pct
from app.domain.scope import Scope, Store
from app.repositories import stock as stock_repo
from app.repositories.products import Category
from app.schemas import (
    NamedRef,
    StockProductRow,
    StockProducts,
    StockStatusCounts,
    StockStoreRow,
    StockStores,
)
from app.services.common import category_ref, period_info, scope_info

PAGE_SIZE = 25
STATUS_ORDER = {status: index for index, status in enumerate(rules.STATUSES)}


@dataclass(frozen=True)
class AssessedRow:
    row: stock_repo.StockSnapshotRow
    assessment: rules.StockAssessment


def season_month() -> str:
    """The month after the data, which the seasonal index looks ahead to."""
    if DATA_END.month == 12:
        return month_key(DATA_END.year + 1, 1)
    return month_key(DATA_END.year, DATA_END.month + 1)


def assessed_rows(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], category: Category | None = None
) -> list[AssessedRow]:
    """Active products with something to say: products with neither stock nor demand are left out."""
    rows = stock_repo.snapshot_rows(conn, store_ids, category.id if category else None)
    assessed = [
        AssessedRow(row, rules.assess(row.stock, row.rate, row.season_index, row.cycle_days)) for row in rows
    ]
    return [item for item in assessed if item.assessment.status in STATUS_ORDER]


def status_counts(rows: list[AssessedRow]) -> StockStatusCounts:
    counted = Counter(item.assessment.status for item in rows)
    return StockStatusCounts(**{status: counted.get(status, 0) for status in rules.STATUSES})


def median_cover(rows: list[AssessedRow]) -> float | None:
    covers = [item.assessment.cover_days for item in rows if item.assessment.cover_days is not None]
    return round(statistics.median(covers), 1) if covers else None


def store_row(
    store: Store, rows: list[AssessedRow], out_days: list[stock_repo.OutOfStockDays]
) -> StockStoreRow:
    open_days = sum(days.open_days for days in out_days)
    missing = sum(days.out_days for days in out_days)
    has_stock = store.closed is None
    return StockStoreRow(
        store=NamedRef(slug=store.slug, name=store.name),
        store_status=store.status,
        counts=status_counts(rows) if has_stock else None,
        median_cover_days=median_cover(rows) if has_stock else None,
        out_of_stock_days=missing,
        out_of_stock_pct=pct(missing, open_days),
    )


def stock_stores(conn: sqlite3.Connection, scope: Scope, period: Period) -> StockStores:
    rows = assessed_rows(conn, scope.store_ids)
    out_days = stock_repo.out_of_stock_by_product(conn, scope.store_ids, period.months)
    rows_by_store: dict[int, list[AssessedRow]] = defaultdict(list)
    for item in rows:
        rows_by_store[item.row.store_id].append(item)
    days_by_store: dict[int, list[stock_repo.OutOfStockDays]] = defaultdict(list)
    for (store_id, _product_id), days in out_days.items():
        days_by_store[store_id].append(days)

    store_rows = [
        store_row(store, rows_by_store[store.id], days_by_store[store.id]) for store in scope.stores
    ]
    # Most products missing first; closed stores, which have no stock left, at the end.
    store_rows.sort(
        key=lambda r: (r.counts is None, -(r.counts.lipsa if r.counts else 0), -(r.out_of_stock_pct or 0))
    )

    all_days = list(out_days.values())
    missing = sum(days.out_days for days in all_days)
    total = StockStoreRow(
        store=NamedRef(slug="", name=scope_name(scope)),
        store_status=scope.store.status if scope.store else "open",
        counts=status_counts(rows) if rows else None,
        median_cover_days=median_cover(rows),
        out_of_stock_days=missing,
        out_of_stock_pct=pct(missing, sum(days.open_days for days in all_days)),
    )
    return StockStores(
        scope=scope_info(scope),
        period=period_info(period),
        as_of=DATA_END.isoformat(),
        safety_days=rules.SAFETY_DAYS,
        total=total,
        rows=store_rows,
    )


def scope_name(scope: Scope) -> str:
    if scope.store:
        return scope.store.name
    return scope.county or "Toată rețeaua"


def sort_key(item: AssessedRow) -> tuple:
    """Most urgent first: lipsa/putin/bine by fewest days of cover then highest demand;
    mult (overstock) by zero demand first, then most days of cover and highest stock."""
    status = item.assessment.status
    cover = item.assessment.cover_days
    if status == "mult":
        return (
            STATUS_ORDER[status],
            cover is not None,
            -(cover or 0.0),
            -item.row.stock,
            item.row.product,
        )
    return (
        STATUS_ORDER[status],
        cover is None,
        cover or 0.0,
        -item.assessment.demand_per_day,
        item.row.product,
    )


def stock_products(
    conn: sqlite3.Connection,
    scope: Scope,
    period: Period,
    category: Category | None,
    statuses: tuple[str, ...],
    page: int,
) -> StockProducts:
    rows = assessed_rows(conn, scope.store_ids, category)
    out_days = stock_repo.out_of_stock_by_product(conn, scope.store_ids, period.months)
    stores = {store.id: store for store in scope.stores}

    selected = sorted((item for item in rows if item.assessment.status in statuses), key=sort_key)
    pages = max(1, math.ceil(len(selected) / PAGE_SIZE))
    page = min(max(page, 1), pages)
    shown = selected[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]

    return StockProducts(
        scope=scope_info(scope),
        period=period_info(period),
        category=category_ref(category),
        as_of=DATA_END.isoformat(),
        season_month=season_month(),
        safety_days=rules.SAFETY_DAYS,
        counts=status_counts(rows),
        statuses=[status for status in rules.STATUSES if status in statuses],
        page=page,
        pages=pages,
        page_size=PAGE_SIZE,
        total_rows=len(selected),
        rows=[product_row(item, stores[item.row.store_id], out_days) for item in shown],
    )


def product_row(
    item: AssessedRow, store: Store, out_days: dict[tuple[int, int], stock_repo.OutOfStockDays]
) -> StockProductRow:
    row, assessment = item.row, item.assessment
    days = out_days.get((row.store_id, row.product_id))
    return StockProductRow(
        store=NamedRef(slug=store.slug, name=store.name),
        product=row.product,
        subcategory=row.subcategory,
        stock=row.stock,
        per_day=round(row.rate, 2),
        cover_days=round(assessment.cover_days, 1) if assessment.cover_days is not None else None,
        out_of_stock_days=days.out_days if days else 0,
        season_index=row.season_index,
        demand_per_day=round(assessment.demand_per_day, 2),
        cycle_days=row.cycle_days,
        cycle_is_store_median=row.cycle_is_store_median,
        recommended=math.ceil(assessment.recommended),
        status=assessment.status,
    )
