"""Charts page endpoints. All accept months, county, store and category."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CategoryDep, Connection, PeriodDep, ScopeDep
from app.schemas import AttainmentChart, CategoryBreakdown, ChartSeries, Metric, RevenueSeries, TopProducts
from app.services import charts as charts_service

router = APIRouter(prefix="/charts", tags=["charts"])


@router.get("/revenue-monthly")
def revenue_monthly(
    conn: Connection, scope: ScopeDep, period: PeriodDep, category: CategoryDep
) -> RevenueSeries:
    return charts_service.revenue_monthly(conn, scope, period, category)


@router.get("/margin-monthly")
def margin_monthly(
    conn: Connection, scope: ScopeDep, period: PeriodDep, category: CategoryDep
) -> ChartSeries:
    return charts_service.monthly_series(conn, scope, period, category, "margin")


@router.get("/receipts-monthly")
def receipts_monthly(
    conn: Connection, scope: ScopeDep, period: PeriodDep, category: CategoryDep
) -> ChartSeries:
    return charts_service.monthly_series(conn, scope, period, category, "receipts")


@router.get("/basket-monthly")
def basket_monthly(
    conn: Connection, scope: ScopeDep, period: PeriodDep, category: CategoryDep
) -> ChartSeries:
    return charts_service.monthly_series(conn, scope, period, category, "basket")


@router.get("/units-monthly")
def units_monthly(conn: Connection, scope: ScopeDep, period: PeriodDep, category: CategoryDep) -> ChartSeries:
    return charts_service.monthly_series(conn, scope, period, category, "units")


@router.get("/categories")
def categories(
    conn: Connection, scope: ScopeDep, period: PeriodDep, category: CategoryDep, metric: Metric = "revenue"
) -> CategoryBreakdown:
    return charts_service.category_breakdown(conn, scope, period, category, metric)


@router.get("/target-attainment")
def target_attainment(conn: Connection, scope: ScopeDep, period: PeriodDep) -> AttainmentChart:
    return charts_service.target_attainment(conn, scope, period)


@router.get("/top-products")
def top_products(
    conn: Connection,
    scope: ScopeDep,
    period: PeriodDep,
    category: CategoryDep,
    metric: Metric = "revenue",
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> TopProducts:
    return charts_service.top_products(conn, scope, period, category, metric, limit)
