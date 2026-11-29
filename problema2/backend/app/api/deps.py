"""Query parameters shared by the endpoints, resolved into domain objects."""

import sqlite3
from typing import Annotated

from fastapi import Depends, HTTPException, Query

from app.config import DEFAULT_PERIOD, PERIOD_OPTIONS
from app.db import get_connection
from app.domain.periods import Period, resolve_period
from app.domain.scope import Scope, Store, UnknownScopeError, resolve_scope
from app.repositories.products import Category, find_category
from app.repositories.stores import load_stores

Connection = Annotated[sqlite3.Connection, Depends(get_connection)]


def get_period(
    months: Annotated[int, Query(description="Length of the period in months: 3, 6 or 18")] = DEFAULT_PERIOD,
) -> Period:
    if months not in PERIOD_OPTIONS:
        raise HTTPException(status_code=422, detail=f"months must be one of {list(PERIOD_OPTIONS)}")
    return resolve_period(months)


def get_stores(conn: Connection) -> list[Store]:
    return load_stores(conn)


def get_scope(
    stores: Annotated[list[Store], Depends(get_stores)],
    county: Annotated[str | None, Query(description="County slug, e.g. 'cluj'")] = None,
    store: Annotated[str | None, Query(description="Store slug, e.g. 'cluj-marasti'")] = None,
) -> Scope:
    try:
        return resolve_scope(stores, county, store)
    except UnknownScopeError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


def get_county_scope(
    stores: Annotated[list[Store], Depends(get_stores)],
    county: Annotated[str | None, Query(description="County slug, e.g. 'cluj'")] = None,
) -> Scope:
    """Scope for the customers page, which stops at county level."""
    try:
        return resolve_scope(stores, county, None)
    except UnknownScopeError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


def get_category(
    conn: Connection,
    category: Annotated[str | None, Query(description="Main category slug, e.g. 'suplimente'")] = None,
) -> Category | None:
    try:
        return find_category(conn, category)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


PeriodDep = Annotated[Period, Depends(get_period)]
StoresDep = Annotated[list[Store], Depends(get_stores)]
ScopeDep = Annotated[Scope, Depends(get_scope)]
CountyScopeDep = Annotated[Scope, Depends(get_county_scope)]
CategoryDep = Annotated[Category | None, Depends(get_category)]
