"""Clarke & Wright savings: start with one trip per store and join the trips that save the most."""

from __future__ import annotations

from collections.abc import Mapping

from lumen.domain import DEPOT_ID, DistanceMatrix, Route, StoreId, TruckLimits
from lumen.routing.base import (
    as_routes,
    check_direct_trips,
    check_reachable_stores,
    is_feasible_path,
    split_off_full_trucks,
)
from lumen.routing.local_search import Paths, improve_routes, merge_into_fleet


class SavingsRouter:
    def __init__(self, local_search: bool = False) -> None:
        self._local_search = local_search

    def route(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
    ) -> list[Route]:
        direct_trips, remaining = split_off_full_trucks(loads, truck.capacity_units)
        check_direct_trips(direct_trips, distances, truck)
        check_reachable_stores(remaining, distances, truck)
        paths = _join_by_savings(remaining, distances, truck)
        if self._local_search:
            paths = improve_routes(paths, remaining, distances, truck)
        paths = merge_into_fleet(paths, remaining, distances, truck, trucks_taken=len(direct_trips))
        return direct_trips + as_routes(paths, remaining)


def _join_by_savings(
    loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
) -> Paths:
    path_of: dict[StoreId, list[StoreId]] = {store: [store] for store in loads}
    for first, second in _pairs_by_saving(sorted(loads), distances):
        joined = _join_at_ends(path_of[first], first, path_of[second], second)
        if joined is None or not is_feasible_path(joined, loads, distances, truck):
            continue
        for store in joined:
            path_of[store] = joined
    unique_paths = {id(path): path for path in path_of.values()}
    return list(unique_paths.values())


def _pairs_by_saving(
    stores: list[StoreId], distances: DistanceMatrix
) -> list[tuple[StoreId, StoreId]]:
    """Store pairs, the pair that saves the most km by sharing a truck first."""

    def saving(pair: tuple[StoreId, StoreId]) -> int:
        first, second = pair
        return (
            distances.km(DEPOT_ID, first)
            + distances.km(DEPOT_ID, second)
            - distances.km(first, second)
        )

    pairs = [
        (a, b)
        for index, a in enumerate(stores)
        for b in stores[index + 1 :]
        if saving((a, b)) > 0
    ]
    return sorted(pairs, key=saving, reverse=True)


def _join_at_ends(
    first_path: list[StoreId], first: StoreId, second_path: list[StoreId], second: StoreId
) -> list[StoreId] | None:
    """Join two different routes so that `first` and `second` become neighbours.

    Possible only when both stores sit at an end of their route.
    """
    if first_path is second_path:
        return None
    if first not in (first_path[0], first_path[-1]) or second not in (second_path[0], second_path[-1]):
        return None
    head = first_path if first_path[-1] == first else first_path[::-1]
    tail = second_path if second_path[0] == second else second_path[::-1]
    return head + tail
