"""Analyses page endpoints. All accept months, county and store, like the rest of the API."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CategoryDep, Connection, PeriodDep, ScopeDep, StoresDep
from app.domain.stock import STATUSES
from app.schemas import (
    BasketAnalysis,
    ProductsAnalysis,
    PromotionsAnalysis,
    SeasonAnalysis,
    StockProducts,
    StockStores,
    StoreProductivity,
)
from app.services.analyses import basket as basket_service
from app.services.analyses import products as products_service
from app.services.analyses import promotions as promotions_service
from app.services.analyses import season as season_service
from app.services.analyses import stock as stock_service
from app.services.analyses import stores as stores_service

router = APIRouter(prefix="/analyses", tags=["analyses"])


def parse_statuses(value: str | None) -> tuple[str, ...]:
    """Comma-separated stock statuses; all of them when none is given."""
    if not value:
        return STATUSES
    statuses = tuple(part.strip() for part in value.split(",") if part.strip())
    unknown = [status for status in statuses if status not in STATUSES]
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown status {unknown}; use {list(STATUSES)}")
    return statuses


@router.get("/stock/stores")
def stock_stores(conn: Connection, scope: ScopeDep, period: PeriodDep) -> StockStores:
    return stock_service.stock_stores(conn, scope, period)


@router.get("/stock/products")
def stock_products(
    conn: Connection,
    scope: ScopeDep,
    period: PeriodDep,
    category: CategoryDep,
    status: Annotated[str | None, Query(description="Comma-separated: lipsa, putin, bine, mult")] = None,
    page: Annotated[
        int, Query(ge=1, description="Page of 25 rows; past the last page shows the last one")
    ] = 1,
) -> StockProducts:
    return stock_service.stock_products(conn, scope, period, category, parse_statuses(status), page)


@router.get("/stores")
def stores(conn: Connection, scope: ScopeDep, period: PeriodDep, network: StoresDep) -> StoreProductivity:
    return stores_service.store_productivity(conn, scope, network, period)


@router.get("/products")
def products(conn: Connection, scope: ScopeDep, period: PeriodDep) -> ProductsAnalysis:
    return products_service.products_analysis(conn, scope, period)


@router.get("/basket")
def basket(conn: Connection, scope: ScopeDep, period: PeriodDep) -> BasketAnalysis:
    return basket_service.basket_analysis(conn, scope, period)


@router.get("/season")
def season(conn: Connection, scope: ScopeDep, period: PeriodDep) -> SeasonAnalysis:
    return season_service.season_analysis(conn, scope, period)


@router.get("/promotions")
def promotions(conn: Connection, scope: ScopeDep, period: PeriodDep) -> PromotionsAnalysis:
    return promotions_service.promotions_analysis(conn, scope, period)
