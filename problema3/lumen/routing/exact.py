"""Provably shortest routes, by dynamic programming. The reference other routers are judged on."""

from __future__ import annotations

from collections.abc import Mapping

from lumen.domain import DEPOT_ID, DistanceMatrix, Route, StoreId, TruckLimits
from lumen.routing.base import (
    FleetTooSmallError,
    as_routes,
    check_direct_trips,
    check_reachable_stores,
    split_off_full_trucks,
)

DEFAULT_MAX_STORES = 10


class TooManyStoresError(ValueError):
    """The exact search grows as 3^n and is only practical for a handful of stores."""


class ExactRouter:
    def __init__(self, max_stores: int = DEFAULT_MAX_STORES) -> None:
        self._max_stores = max_stores

    def route(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
    ) -> list[Route]:
        direct_trips, remaining = split_off_full_trucks(loads, truck.capacity_units)
        check_direct_trips(direct_trips, distances, truck)
        if not remaining:
            return direct_trips
        check_reachable_stores(remaining, distances, truck)
        if len(remaining) > self._max_stores:
            raise TooManyStoresError(
                f"{len(remaining)} stores to route, the exact router handles {self._max_stores}"
            )
        stores = sorted(remaining)
        tours = _shortest_tour_per_subset(stores, distances)
        feasible = {
            subset: tour
            for subset, tour in tours.items()
            if _subset_load(subset, stores, remaining) <= truck.capacity_units
            and truck.allows_route_km(tour[0])
        }
        trucks_left = None if truck.max_trucks is None else truck.max_trucks - len(direct_trips)
        paths = _cheapest_partition(len(stores), feasible, trucks_left)
        return direct_trips + as_routes(paths, remaining)


def _shortest_tour_per_subset(
    stores: list[StoreId], distances: DistanceMatrix
) -> dict[int, tuple[int, list[StoreId]]]:
    """Held-Karp: for every subset of stores, the km and order of the best depot round trip."""
    count = len(stores)
    # best[(subset, last)] = (km from the depot through `subset` ending at `last`, previous stop)
    best: dict[tuple[int, int], tuple[int, int | None]] = {
        (1 << i, i): (distances.km(DEPOT_ID, stores[i]), None) for i in range(count)
    }
    for subset in range(1, 1 << count):
        for last in range(count):
            if (subset, last) not in best:
                continue
            km_so_far = best[(subset, last)][0]
            for following in range(count):
                if subset >> following & 1:
                    continue
                key = (subset | 1 << following, following)
                km = km_so_far + distances.km(stores[last], stores[following])
                if key not in best or km < best[key][0]:
                    best[key] = (km, last)

    tours: dict[int, tuple[int, list[StoreId]]] = {}
    for subset in range(1, 1 << count):
        members = [i for i in range(count) if subset >> i & 1]
        last = min(members, key=lambda i: best[(subset, i)][0] + distances.km(stores[i], DEPOT_ID))
        km = best[(subset, last)][0] + distances.km(stores[last], DEPOT_ID)
        tours[subset] = (km, _trace_back(subset, last, best, stores))
    return tours


def _trace_back(
    subset: int,
    last: int | None,
    best: Mapping[tuple[int, int], tuple[int, int | None]],
    stores: list[StoreId],
) -> list[StoreId]:
    order: list[StoreId] = []
    while last is not None:
        order.append(stores[last])
        previous = best[(subset, last)][1]
        subset ^= 1 << last
        last = previous
    return order[::-1]


def _subset_load(subset: int, stores: list[StoreId], loads: Mapping[StoreId, int]) -> int:
    return sum(loads[store] for i, store in enumerate(stores) if subset >> i & 1)


def _cheapest_partition(
    count: int,
    feasible_tours: Mapping[int, tuple[int, list[StoreId]]],
    max_trucks: int | None,
) -> list[list[StoreId]]:
    """Split all stores into truck-sized tours with the smallest total km."""
    everything = (1 << count) - 1
    if everything == 0:
        return []
    truck_counts = range(1, (count if max_trucks is None else min(count, max_trucks)) + 1)
    # cheapest[trucks][covered] = (km to serve `covered` with exactly `trucks` tours, last tour)
    cheapest: list[dict[int, tuple[int, int]]] = [{0: (0, 0)}]
    for trucks in truck_counts:
        cheapest.append(_add_one_tour(cheapest[trucks - 1], feasible_tours, everything))

    complete = [trucks for trucks in truck_counts if everything in cheapest[trucks]]
    if not complete:
        raise FleetTooSmallError(f"{count} stores do not fit in {max_trucks} trucks")
    trucks = min(complete, key=lambda used: cheapest[used][everything][0])

    paths: list[list[StoreId]] = []
    covered = everything
    while covered:
        tour = cheapest[trucks][covered][1]
        paths.append(feasible_tours[tour][1])
        covered ^= tour
        trucks -= 1
    return paths


def _add_one_tour(
    previous: Mapping[int, tuple[int, int]],
    feasible_tours: Mapping[int, tuple[int, list[StoreId]]],
    everything: int,
) -> dict[int, tuple[int, int]]:
    """Extend every partial cover by one more tour that takes its lowest uncovered store."""
    extended: dict[int, tuple[int, int]] = {}
    for covered, (km_so_far, _) in previous.items():
        uncovered = everything ^ covered
        if uncovered == 0:
            continue
        lowest_store = uncovered & -uncovered
        tour = uncovered
        while tour:
            if tour & lowest_store and tour in feasible_tours:
                km = km_so_far + feasible_tours[tour][0]
                key = covered | tour
                if key not in extended or km < extended[key][0]:
                    extended[key] = (km, tour)
            tour = (tour - 1) & uncovered
    return extended
