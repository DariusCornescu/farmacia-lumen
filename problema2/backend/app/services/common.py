"""Small builders shared by the services."""

from app.domain.periods import Period, all_months
from app.domain.scope import Scope, Store
from app.repositories.products import Category
from app.schemas import NamedRef, PeriodInfo, ScopeInfo
from app.services.kpis import FactTable


def period_info(period: Period) -> PeriodInfo:
    return PeriodInfo(
        length=period.length,
        months=list(period.months),
        comparison_months=list(period.comparison_months) if period.comparison_months else None,
    )


def scope_info(scope: Scope) -> ScopeInfo:
    county = NamedRef(slug=scope.county_slug, name=scope.county) if scope.county_slug else None
    store = NamedRef(slug=scope.store.slug, name=scope.store.name) if scope.store else None
    return ScopeInfo(level=scope.level, county=county, store=store)


def category_ref(category: Category | None) -> NamedRef | None:
    return NamedRef(slug=category.slug, name=category.name) if category else None


def sparkline(store: Store, facts: FactTable) -> list[float | None]:
    """Monthly revenue over the whole data range; None where the store has no sales that month."""
    return [
        round(fact.revenue, 2) if (fact := facts.get(store.id, month)) else None for month in all_months()
    ]


def group_by_county(stores: tuple[Store, ...]) -> dict[str, list[Store]]:
    """Stores per county slug, counties in alphabetical order of their name."""
    grouped: dict[str, list[Store]] = {}
    for store in sorted(stores, key=lambda s: (s.county, s.id)):
        grouped.setdefault(store.county_slug, []).append(store)
    return grouped
