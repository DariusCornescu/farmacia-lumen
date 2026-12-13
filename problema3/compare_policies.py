"""Run the baseline and the need-based policy on the same days and print them side by side.

The need-based policy is run once per route-length limit, so the table shows how much of its
saving depends on routes longer than a truck can realistically drive in a day.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from lumen.allocation import NeedBasedAllocator
from lumen.forecast import DemandEstimator
from lumen.metrics import Metrics, MetricsCollector
from lumen.policies.baseline import BaselinePolicy
from lumen.policies.need_based import NeedBasedPolicy
from lumen.routing.aco import AcoRouter
from lumen.routing.base import Router
from lumen.routing.comparison import OptimalityGap, RouterWithReference
from lumen.routing.direct import DirectRouter
from lumen.routing.exact import ExactRouter
from lumen.routing.savings import SavingsRouter
from lumen.scenario import Scenario, load_scenario
from lumen.shelf_life import SellThroughRule
from lumen.simulator import Simulator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "problema3.db"
# 1,300 km is a long but drivable day. 1,050 km allows nothing the baseline does not already do:
# its longest trip is the 1,048 km round trip to Oradea.
DEFAULT_ROUTE_LIMITS_KM = (1300, 1050)
LABEL_WIDTH = 24
COLUMN_WIDTH = 13


@dataclass(frozen=True)
class Row:
    label: str
    value_of: Callable[[Metrics], int]
    must_not_worsen: bool = False


ROWS = (
    Row("Out-of-stock episodes", lambda m: m.out_of_stock_episodes, must_not_worsen=True),
    Row("Km driven", lambda m: m.km_driven, must_not_worsen=True),
    Row("Expired units, total", lambda m: m.expired_units, must_not_worsen=True),
    Row("  at the depot", lambda m: m.expired_units_depot),
    Row("  in stores", lambda m: m.expired_units_stores),
    Row("Lost sales, units", lambda m: m.lost_sales_units),
    Row("Trips", lambda m: m.trips),
    Row("Longest route, km", lambda m: m.longest_route_km),
    Row("Units delivered", lambda m: m.units_delivered),
    Row("Units sold", lambda m: m.units_sold),
)


@dataclass(frozen=True)
class Variant:
    """One run of the need-based policy under a route-length limit."""

    label: str
    metrics: Metrics
    gap: OptimalityGap


def run_baseline(scenario: Scenario) -> Metrics:
    collector = MetricsCollector()
    Simulator(scenario, BaselinePolicy(), DirectRouter(), observers=(collector,)).run()
    return collector.metrics


def run_need_based(
    scenario: Scenario,
    max_route_km: int | None,
    use_promotions: bool = False,
    router_name: str = "aco",
) -> Variant:
    estimator = DemandEstimator(promotions=scenario.promotions if use_promotions else ())
    sell_through = SellThroughRule()
    base_router: Router = SavingsRouter(local_search=True) if router_name == "savings" else AcoRouter()
    router = RouterWithReference(base_router, ExactRouter())
    collector = MetricsCollector()
    Simulator(
        scenario,
        NeedBasedPolicy(estimator, sell_through),
        router,
        allocator=NeedBasedAllocator(estimator, sell_through),
        max_route_km=max_route_km,
        observers=(collector,),
    ).run()
    label = "No limit" if max_route_km is None else f"<= {max_route_km:,} km"
    return Variant(label, collector.metrics, router.gap)


def format_comparison(baseline: Metrics, variants: Sequence[Variant]) -> str:
    header = f"{'':<{LABEL_WIDTH}}{'Baseline':>{COLUMN_WIDTH}}"
    header += "".join(f"{variant.label:>{COLUMN_WIDTH}}" for variant in variants)
    lines = [header]
    for row in ROWS:
        line = f"{row.label:<{LABEL_WIDTH}}{row.value_of(baseline):>{COLUMN_WIDTH},}"
        line += "".join(f"{row.value_of(v.metrics):>{COLUMN_WIDTH},}" for v in variants)
        lines.append(line)
    return "\n".join(lines)


def format_changes(baseline: Metrics, variants: Sequence[Variant]) -> str:
    header = f"{'Change vs baseline':<{LABEL_WIDTH}}{'':>{COLUMN_WIDTH}}"
    header += "".join(f"{variant.label:>{COLUMN_WIDTH}}" for variant in variants)
    lines = [header]
    for row in ROWS:
        if not row.must_not_worsen:
            continue
        before = row.value_of(baseline)
        line = f"{row.label:<{LABEL_WIDTH}}{'':>{COLUMN_WIDTH}}"
        line += "".join(
            f"{row.value_of(v.metrics) / before - 1:>+{COLUMN_WIDTH}.1%}" for v in variants
        )
        lines.append(line)
    return "\n".join(lines)


def format_gap(variant: Variant) -> str:
    gap = variant.gap
    return (
        f"  {variant.label:<12} {gap.gap:+.2%} km over {gap.days_compared} days "
        f"({gap.days_at_optimum} at the optimum, worst day {gap.worst_day_gap:+.2%}, "
        f"{gap.days_skipped} days too large for the exact router)"
    )


def worsened_metrics(baseline: Metrics, candidate: Metrics) -> list[str]:
    return [
        row.label
        for row in ROWS
        if row.must_not_worsen and row.value_of(candidate) > row.value_of(baseline)
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path")
    parser.add_argument(
        "--max-route-km",
        type=int,
        nargs="*",
        default=list(DEFAULT_ROUTE_LIMITS_KM),
        help="route-length limits to compare, in km (the unlimited run is always included)",
    )
    parser.add_argument(
        "--promotions",
        action="store_true",
        help="use the promotion calendar when estimating demand (off by default, matching README.md)",
    )
    parser.add_argument(
        "--no-promotions",
        action="store_true",
        help="ignore the promotion calendar when estimating demand (default)",
    )
    parser.add_argument(
        "--router",
        choices=("aco", "savings"),
        default="aco",
        help="routing method for the need-based policy (aco or Clarke & Wright + local search)",
    )
    args = parser.parse_args()
    if not args.db.exists():
        print(f"Database not found at {args.db}. Run prepare_db.py first.", file=sys.stderr)
        return 2

    scenario = load_scenario(args.db)
    baseline = run_baseline(scenario)
    use_promotions = args.promotions and not args.no_promotions
    variants = [
        run_need_based(scenario, limit, use_promotions, args.router)
        for limit in (None, *args.max_route_km)
    ]

    router_label = "Clarke & Wright + local search" if args.router == "savings" else "ACO"
    print(f"{scenario.first_day} to {scenario.last_day}, same supplier receipts and demand")
    print(f"Need-based policy with {router_label} routing, under each limit on the length of one route")
    print(f"Demand estimate uses the promotion calendar: {'yes' if use_promotions else 'no'}\n")
    print(format_comparison(baseline, variants))
    print()
    print(format_changes(baseline, variants))
    print(f"\n{router_label} vs exact optimum:")
    for variant in variants:
        print(format_gap(variant))

    failures = {v.label: worsened_metrics(baseline, v.metrics) for v in variants}
    failures = {label: worse for label, worse in failures.items() if worse}
    if failures:
        for label, worse in failures.items():
            print(f"\n{label}: WORSE than the baseline on {', '.join(worse)}")
        return 1
    print("\nNo variant is worse than the baseline on out-of-stock episodes, km or expired units.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
