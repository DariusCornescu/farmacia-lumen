"""Stores section: monthly revenue per square metre and per employee.

Revenue is divided by the months each store was open in the period, so a store that opened or
closed inside the period is compared fairly. Ranks and medians are over the whole network.
"""

import sqlite3
import statistics

from app.domain.periods import Period
from app.domain.scope import Scope, Store
from app.repositories.sales import store_month_facts
from app.schemas import NamedRef, StoreProductivity, StoreProductivityRow
from app.services.common import period_info, scope_info
from app.services.kpis import FactTable

DAYS_PER_MONTH = 30.4375


def per_unit(revenue_per_month: float | None, size: int | None) -> float | None:
    if revenue_per_month is None or not size:
        return None
    return round(revenue_per_month / size, 2)


def ranks(values: dict[int, float | None]) -> dict[int, int]:
    """1 for the highest value; stores without a value get no rank."""
    ordered = sorted((v, store_id) for store_id, v in values.items() if v is not None)
    return {store_id: len(ordered) - index for index, (_value, store_id) in enumerate(ordered)}


def median(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return round(statistics.median(present), 2) if present else None


def store_row(store: Store, period: Period, facts: FactTable) -> StoreProductivityRow:
    active_months = store.open_days_in(period.months) / DAYS_PER_MONTH
    revenue = facts.total("revenue", [store.id], period.months)
    per_month = revenue / active_months if active_months > 0 else None
    return StoreProductivityRow(
        store=NamedRef(slug=store.slug, name=store.name),
        store_status=store.status,
        sqm=store.sqm,
        staff=store.staff,
        active_months=round(active_months, 2),
        revenue=round(revenue, 2),
        revenue_per_month=round(per_month, 2) if per_month is not None else None,
        per_sqm=per_unit(per_month, store.sqm),
        per_staff=per_unit(per_month, store.staff),
        rank_sqm=None,
        rank_staff=None,
    )


def store_productivity(
    conn: sqlite3.Connection, scope: Scope, network: list[Store], period: Period
) -> StoreProductivity:
    facts = FactTable(store_month_facts(conn))
    rows = {store.id: store_row(store, period, facts) for store in network}
    sqm_ranks = ranks({store_id: row.per_sqm for store_id, row in rows.items()})
    staff_ranks = ranks({store_id: row.per_staff for store_id, row in rows.items()})

    in_scope = [
        rows[store.id].model_copy(
            update={"rank_sqm": sqm_ranks.get(store.id), "rank_staff": staff_ranks.get(store.id)}
        )
        for store in scope.stores
    ]
    # Highest revenue per square metre first; stores closed all period at the end.
    in_scope.sort(key=lambda row: (row.per_sqm is None, -(row.per_sqm or 0)))
    return StoreProductivity(
        scope=scope_info(scope),
        period=period_info(period),
        network_median_per_sqm=median([row.per_sqm for row in rows.values()]),
        network_median_per_staff=median([row.per_staff for row in rows.values()]),
        ranked_stores=len(sqm_ranks),
        rows=in_scope,
    )
