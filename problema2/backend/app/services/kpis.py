"""The four headline indicators and the fair comparison with last year."""

from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.periods import Period, year_before
from app.domain.rules import growth_pct, pct, target_status
from app.domain.scope import Store
from app.repositories.sales import StoreMonthFact
from app.schemas import ComparisonInfo, Kpis, MetricKpi, ProfitKpi, TargetKpi

Targets = dict[tuple[int, str], float]


class FactTable:
    """Store-month facts with simple sums over stores and months."""

    def __init__(self, facts: Iterable[StoreMonthFact]) -> None:
        self._by_key = {(f.store_id, f.month): f for f in facts}

    def get(self, store_id: int, month: str) -> StoreMonthFact | None:
        return self._by_key.get((store_id, month))

    def total(self, attribute: str, store_ids: Iterable[int], months: Iterable[str]) -> float:
        months = tuple(months)
        return sum(
            getattr(fact, attribute)
            for store_id in store_ids
            for month in months
            if (fact := self._by_key.get((store_id, month))) is not None
        )

    def total_pairs(self, attribute: str, pairs: Iterable[tuple[int, str]]) -> float:
        return sum(getattr(fact, attribute) for key in pairs if (fact := self._by_key.get(key)) is not None)


@dataclass(frozen=True)
class TargetProgress:
    revenue: float
    target: float

    @property
    def attainment_pct(self) -> float | None:
        return pct(self.revenue, self.target)

    @property
    def status(self) -> str:
        return target_status(self.attainment_pct)


def target_progress(
    stores: Iterable[Store], months: Iterable[str], facts: FactTable, targets: Targets
) -> TargetProgress:
    """Revenue and target summed over the store-months that have a target."""
    months = tuple(months)
    pairs = [(s.id, m) for s in stores for m in months if (s.id, m) in targets]
    return TargetProgress(
        revenue=round(facts.total_pairs("revenue", pairs), 2),
        target=round(sum(targets[pair] for pair in pairs), 2),
    )


def comparable_pairs(stores: Iterable[Store], period: Period) -> list[tuple[int, str]]:
    """Store-months that can be compared with last year: the store was open in both months.

    This keeps a newly opened store from inflating growth and a closed one from deflating it.
    """
    if not period.has_comparison:
        return []
    return [(s.id, m) for s in stores for m in period.months if s.is_comparable_in(m)]


def growth(attribute: str, pairs: list[tuple[int, str]], facts: FactTable) -> float | None:
    current = facts.total_pairs(attribute, pairs)
    previous = facts.total_pairs(attribute, [(store_id, year_before(month)) for store_id, month in pairs])
    return growth_pct(current, previous)


def comparison_info(
    stores: tuple[Store, ...], period: Period, pairs: list[tuple[int, str]]
) -> ComparisonInfo:
    active = [s for s in stores if any(s.is_open_in(m) for m in period.months)]
    comparable = {store_id for store_id, _month in pairs}
    if not period.has_comparison:
        reason = "full_range"
    elif not pairs:
        reason = "no_history"
    else:
        reason = "ok"
    return ComparisonInfo(
        available=reason == "ok", reason=reason, comparable_stores=len(comparable), total_stores=len(active)
    )


def build_kpis(stores: tuple[Store, ...], period: Period, facts: FactTable, targets: Targets) -> Kpis:
    store_ids = [s.id for s in stores]
    revenue = facts.total("revenue", store_ids, period.months)
    profit = facts.total("profit", store_ids, period.months)
    receipts = facts.total("receipts", store_ids, period.months)
    progress = target_progress(stores, period.months, facts, targets)
    pairs = comparable_pairs(stores, period)
    return Kpis(
        revenue=MetricKpi(value=round(revenue, 2), delta_pct=growth("revenue", pairs, facts)),
        profit=ProfitKpi(
            value=round(profit, 2), margin_pct=pct(profit, revenue), delta_pct=growth("profit", pairs, facts)
        ),
        target=TargetKpi(
            attainment_pct=progress.attainment_pct,
            status=progress.status,
            revenue=progress.revenue,
            target=progress.target,
        ),
        receipts=MetricKpi(value=receipts, delta_pct=growth("receipts", pairs, facts)),
        comparison=comparison_info(stores, period, pairs),
    )
