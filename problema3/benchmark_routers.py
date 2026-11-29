"""Compare routing methods on the daily problems the need-based policy actually produces.

The policy is run once with the ACO router and every day's routing problem is recorded. Each
method then solves exactly the same problems. On the days small enough for it, the exact router
is the reference. On the larger days there is no proven optimum, so methods are compared with
the best plan any of them found.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from lumen import experiments
from lumen.domain import DistanceMatrix, Route, StoreId, TruckLimits
from lumen.routing.aco import AcoRouter
from lumen.routing.base import Router
from lumen.routing.direct import DirectRouter
from lumen.routing.exact import ExactRouter, TooManyStoresError
from lumen.routing.genetic import GeneticRouter, GeneticSettings
from lumen.routing.nearest_neighbour import NearestNeighbourRouter
from lumen.routing.savings import SavingsRouter
from lumen.scenario import load_scenario

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "problema3.db"
DEFAULT_MAX_ROUTE_KM = 1300
# The exact search grows as 3^n: 13 stores take a few seconds, 14 take three times longer.
DEFAULT_EXACT_MAX_STORES = 13
LABEL_WIDTH = 34

Problem = dict[StoreId, int]

METHODS: tuple[tuple[str, Router], ...] = (
    ("One trip per store", DirectRouter()),
    ("Nearest neighbour", NearestNeighbourRouter()),
    ("Clarke & Wright", SavingsRouter()),
    ("Clarke & Wright + local search", SavingsRouter(local_search=True)),
    ("Genetic", GeneticRouter()),
    ("Genetic + local search", GeneticRouter(GeneticSettings(local_search=True))),
    ("Ant colony + 2-opt", AcoRouter()),
)


class RecordingRouter:
    """Routes with another router and keeps every problem it was asked to solve."""

    def __init__(self, router: Router) -> None:
        self._router = router
        self.problems: list[Problem] = []

    def route(
        self, loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
    ) -> list[Route]:
        self.problems.append(dict(loads))
        return self._router.route(loads, distances, truck)


@dataclass(frozen=True)
class Result:
    name: str
    km_per_problem: list[int | None]
    seconds: float

    def total_km(self, problem_indexes: Sequence[int]) -> int:
        return sum(self.km_per_problem[index] or 0 for index in problem_indexes)


def solve_all(
    name: str,
    router: Router,
    problems: Sequence[Problem],
    distances: DistanceMatrix,
    truck: TruckLimits,
) -> Result:
    km_per_problem: list[int | None] = []
    started = time.perf_counter()
    for loads in problems:
        try:
            routes = router.route(loads, distances, truck)
        except TooManyStoresError:
            km_per_problem.append(None)
            continue
        km_per_problem.append(sum(distances.route_km(route) for route in routes))
    return Result(name, km_per_problem, time.perf_counter() - started)


def format_table(
    results: Sequence[Result], reference_km: Sequence[int | None], problem_count: int
) -> str:
    """One row per method, over the problems that have a reference km."""
    compared = [index for index, km in enumerate(reference_km) if km is not None]
    reference_total = sum(reference_km[index] or 0 for index in compared)
    lines = [
        f"{'':<{LABEL_WIDTH}}{'Km':>10}{'Over ref':>10}{'Worst day':>11}{'At ref':>10}"
        f"{'Seconds':>9}{'ms/day':>9}"
    ]
    for result in results:
        if any(result.km_per_problem[index] is None for index in compared):
            continue
        gaps = [
            (result.km_per_problem[index] or 0) / (reference_km[index] or 1) - 1
            for index in compared
        ]
        at_reference = sum(1 for gap in gaps if gap == 0)
        lines.append(
            f"{result.name:<{LABEL_WIDTH}}{result.total_km(compared):>10,}"
            f"{result.total_km(compared) / reference_total - 1:>+10.2%}{max(gaps):>+11.2%}"
            f"{f'{at_reference}/{len(compared)}':>10}{result.seconds:>9.1f}"
            f"{1000 * result.seconds / problem_count:>9.1f}"
        )
    return "\n".join(lines)


def best_known_km(results: Sequence[Result], problem_indexes: Sequence[int]) -> list[int | None]:
    """Per problem, the shortest plan any method found; None outside `problem_indexes`."""
    wanted = set(problem_indexes)
    count = len(results[0].km_per_problem)
    return [
        min(km for result in results if (km := result.km_per_problem[index]) is not None)
        if index in wanted
        else None
        for index in range(count)
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path")
    parser.add_argument(
        "--max-route-km",
        type=int,
        default=DEFAULT_MAX_ROUTE_KM,
        help="longest route one truck may drive; 0 means no limit",
    )
    parser.add_argument(
        "--exact-max-stores",
        type=int,
        default=DEFAULT_EXACT_MAX_STORES,
        help="largest daily problem the exact reference is asked to solve",
    )
    args = parser.parse_args()
    if not args.db.exists():
        print(f"Database not found at {args.db}. Run prepare_db.py first.", file=sys.stderr)
        return 2

    scenario = load_scenario(args.db)
    max_route_km = args.max_route_km or None
    truck = TruckLimits(scenario.truck_capacity_units, max_route_km)

    recorder = RecordingRouter(AcoRouter())
    experiments.run(scenario, experiments.need_based(router=recorder), max_route_km)
    problems = recorder.problems

    results = [
        solve_all(name, router, problems, scenario.distances, truck) for name, router in METHODS
    ]
    exact = solve_all(
        "Exact", ExactRouter(args.exact_max_stores), problems, scenario.distances, truck
    )
    small = [index for index, km in enumerate(exact.km_per_problem) if km is not None]
    large = [index for index, km in enumerate(exact.km_per_problem) if km is None]

    limit = "no route limit" if max_route_km is None else f"routes up to {max_route_km:,} km"
    print(f"{len(problems)} daily routing problems from the need-based policy, {limit}")

    print(f"\n{len(small)} problems with up to {args.exact_max_stores} stores: reference = proven optimum")
    print(format_table([*results, exact], exact.km_per_problem, len(problems)))

    print(f"\n{len(large)} larger problems: reference = best plan found by any method (not proven)")
    print(format_table(results, best_known_km(results, large), len(problems)))

    print(f"\nAll {len(problems)} problems: reference = best plan found by any method or the exact router")
    everything = range(len(problems))
    print(format_table(results, best_known_km([*results, exact], everything), len(problems)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
