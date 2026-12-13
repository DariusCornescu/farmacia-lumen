"""The simplest multi-stop router: always drive to the closest store that still fits."""

from __future__ import annotations

from collections.abc import Mapping

from lumen.domain import DEPOT_ID, DistanceMatrix, LocationId, Route, StoreId, TruckLimits
from lumen.routing.base import (
    as_routes,
    check_direct_trips,
    check_reachable_stores,
    is_feasible_path,
    split_off_full_trucks,
)
from lumen.routing.local_search import Paths, merge_into_fleet


class NearestNeighbourRouter:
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
        paths = _build_paths(remaining, distances, truck)
        paths = merge_into_fleet(paths, remaining, distances, truck, trucks_taken=len(direct_trips))
        return direct_trips + as_routes(paths, remaining)


def _build_paths(
    loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
) -> Paths:
    unvisited = set(loads)
    paths: Paths = []
    current: list[StoreId] = []
    while unvisited:
        position: LocationId = current[-1] if current else DEPOT_ID
        reachable = [
            store
            for store in sorted(unvisited)
            if is_feasible_path([*current, store], loads, distances, truck)
        ]
        if not reachable and not current:
            raise ValueError(f"no truck can reach stores {sorted(unvisited)} within its limits")
        if not reachable:
            paths.append(current)
            current = []
            continue
        nearest = min(reachable, key=lambda store: distances.km(position, store))
        current.append(nearest)
        unvisited.remove(nearest)
    if current:
        paths.append(current)
    return paths
