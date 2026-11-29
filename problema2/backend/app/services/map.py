"""Map page: county values with color steps, store points, and the detail panel."""

import sqlite3

from app.domain.periods import Period, all_months
from app.domain.rules import pct
from app.domain.scope import Scope, Store
from app.repositories import customers as customers_repo
from app.repositories import sales as sales_repo
from app.repositories.targets import monthly_targets
from app.schemas import (
    CountyRank,
    LegendStep,
    MapCounty,
    MapResponse,
    MapStore,
    Measure,
    NamedRef,
    StoreLabel,
    StoreProfile,
    StoreRow,
    SummaryResponse,
)
from app.services.common import group_by_county, period_info, scope_info, sparkline
from app.services.kpis import FactTable, Targets, build_kpis, target_progress

BUCKET_COUNT = 5


def measure_value(
    measure: Measure, stores: list[Store], period: Period, facts: FactTable, targets: Targets
) -> float | None:
    """A county's (or any store group's) value for the selected measure; None without data."""
    store_ids = [s.id for s in stores]
    if measure == "target":
        return target_progress(stores, period.months, facts, targets).attainment_pct
    if not any(facts.get(store_id, month) for store_id in store_ids for month in period.months):
        return None
    return round(facts.total(measure, store_ids, period.months), 2)


def assign_buckets(values: dict[str, float]) -> dict[str, int]:
    """Split the values into five equal-sized steps, 1 = lowest, 5 = highest."""
    ordered = sorted(values, key=lambda key: values[key])
    return {key: 1 + rank * BUCKET_COUNT // len(ordered) for rank, key in enumerate(ordered)}


def legend_steps(values: dict[str, float], buckets: dict[str, int]) -> list[LegendStep]:
    steps = []
    for bucket in range(1, BUCKET_COUNT + 1):
        members = [values[key] for key, assigned in buckets.items() if assigned == bucket]
        if members:
            steps.append(LegendStep(bucket=bucket, min=min(members), max=max(members)))
    return steps


def build_map(
    conn: sqlite3.Connection, stores: tuple[Store, ...], period: Period, measure: Measure
) -> MapResponse:
    facts = FactTable(sales_repo.store_month_facts(conn))
    targets = monthly_targets(conn)
    by_county = group_by_county(stores)
    values = {
        slug: measure_value(measure, group, period, facts, targets) for slug, group in by_county.items()
    }
    known = {slug: value for slug, value in values.items() if value is not None}
    buckets = assign_buckets(known) if measure != "target" and known else {}

    counties = []
    for slug, group in by_county.items():
        progress = target_progress(group, period.months, facts, targets)
        counties.append(
            MapCounty(
                slug=slug,
                name=group[0].county,
                store_count=len(group),
                value=values[slug],
                bucket=buckets.get(slug),
                target_status=progress.status if measure == "target" else None,
            )
        )
    return MapResponse(
        period=period_info(period),
        measure=measure,
        counties=counties,
        legend=legend_steps(known, buckets) if buckets else [],
        stores=[map_store(store, period, facts, targets) for store in stores],
        sparkline_months=list(all_months()),
    )


def map_store(store: Store, period: Period, facts: FactTable, targets: Targets) -> MapStore:
    progress = target_progress([store], period.months, facts, targets)
    return MapStore(
        slug=store.slug,
        name=store.name,
        city=store.city,
        county_slug=store.county_slug,
        lat=store.lat,
        lon=store.lon,
        status=store.status,
        closed_on=store.closed.isoformat() if store.closed else None,
        revenue=round(facts.total("revenue", [store.id], period.months), 2),
        target_pct=progress.attainment_pct,
        target_status=progress.status,
        sparkline=sparkline(store, facts),
    )


def county_ranking(
    stores: tuple[Store, ...], period: Period, measure: Measure, facts: FactTable, targets: Targets
) -> list[CountyRank]:
    """Every county sorted by the selected measure, highest first; counties without data go last."""
    rows = []
    for slug, group in group_by_county(stores).items():
        value = measure_value(measure, group, period, facts, targets)
        status = target_progress(group, period.months, facts, targets).status
        rows.append((slug, group[0].county, value, status))
    largest = max((value for _s, _n, value, _st in rows if value is not None), default=0)
    rows.sort(key=lambda row: (row[2] is None, -(row[2] or 0)))
    return [
        CountyRank(
            slug=slug,
            name=name,
            value=value,
            target_status=status,
            bar_pct=round(100 * value / largest, 1) if value and largest > 0 else 0.0,
        )
        for slug, name, value, status in rows
    ]


def store_rows(
    stores: tuple[Store, ...], period: Period, facts: FactTable, targets: Targets
) -> list[StoreRow]:
    rows = []
    for store in stores:
        progress = target_progress([store], period.months, facts, targets)
        rows.append(
            StoreRow(
                slug=store.slug,
                name=store.name,
                status=store.status,
                revenue=round(facts.total("revenue", [store.id], period.months), 2),
                target_pct=progress.attainment_pct,
                target_status=progress.status,
                sparkline=sparkline(store, facts),
            )
        )
    return sorted(rows, key=lambda row: -row.revenue)


def store_label(store: Store) -> StoreLabel:
    if store.closed:
        return StoreLabel(kind="closed", date=store.closed.isoformat())
    kind = "opened_recently" if store.status == "new" else "open_since"
    return StoreLabel(kind=kind, date=store.opened.isoformat())


def store_profile(conn: sqlite3.Connection, store: Store, period: Period) -> StoreProfile:
    with_card, total = sales_repo.card_receipt_counts(conn, (store.id,), period.months)
    return StoreProfile(
        name=store.name,
        city=store.city,
        county=NamedRef(slug=store.county_slug, name=store.county),
        address=store.address,
        label=store_label(store),
        sqm=store.sqm,
        staff=store.staff,
        card_receipt_share_pct=pct(with_card, total),
    )


def build_summary(
    conn: sqlite3.Connection, scope: Scope, period: Period, measure: Measure
) -> SummaryResponse:
    facts = FactTable(sales_repo.store_month_facts(conn))
    targets = monthly_targets(conn)
    response = SummaryResponse(
        scope=scope_info(scope),
        period=period_info(period),
        measure=measure,
        kpis=build_kpis(scope.stores, period, facts, targets),
        counties=None,
        card_members=None,
        stores=None,
        store=None,
        sparkline_months=list(all_months()),
    )
    if scope.level == "country":
        response.counties = county_ranking(scope.stores, period, measure, facts, targets)
    elif scope.level == "county":
        response.card_members = sum(
            row.members for row in customers_repo.birth_year_counts(conn, scope.county)
        )
        response.stores = store_rows(scope.stores, period, facts, targets)
    else:
        response.store = store_profile(conn, scope.store, period)
    return response
