"""Local improvement of routes: 2-opt inside a route, moving a store between routes, merging."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from lumen.domain import DistanceMatrix, StoreId, TruckLimits
from lumen.routing.base import FleetTooSmallError, is_feasible_path, path_km

Paths = list[list[StoreId]]


def two_opt(stops: Sequence[StoreId], distances: DistanceMatrix) -> list[StoreId]:
    """Return the stops of one route in an order that no single reversal can shorten."""
    best = list(stops)
    best_km = path_km(best, distances)
    improved = True
    while improved:
        improved = False
        for start in range(len(best) - 1):
            for end in range(start + 1, len(best)):
                candidate = best[:start] + best[start : end + 1][::-1] + best[end + 1 :]
                candidate_km = path_km(candidate, distances)
                if candidate_km < best_km:
                    best, best_km, improved = candidate, candidate_km, True
    return best


def improve_routes(
    paths: Sequence[Sequence[StoreId]],
    loads: Mapping[StoreId, int],
    distances: DistanceMatrix,
    truck: TruckLimits,
) -> Paths:
    """Alternate 2-opt inside each route with moving one store to another route, until neither
    shortens the plan."""
    current = [two_opt(path, distances) for path in paths if path]
    while True:
        moved = _best_relocation(current, loads, distances, truck)
        if moved is None:
            return current
        current = [two_opt(path, distances) for path in moved if path]


def merge_into_fleet(
    paths: Sequence[Sequence[StoreId]],
    loads: Mapping[StoreId, int],
    distances: DistanceMatrix,
    truck: TruckLimits,
    trucks_taken: int = 0,
) -> Paths:
    """Join routes, cheapest join first, until there are no more routes than trucks.

    `trucks_taken` counts trucks already committed elsewhere, such as full direct truckloads.
    """
    current = [list(path) for path in paths]
    while not truck.allows_trucks(trucks_taken + len(current)):
        merged = _cheapest_merge(current, loads, distances, truck)
        if merged is None:
            merged = _dissolve_one_route(current, loads, distances, truck)
        if merged is None:
            raise FleetTooSmallError(
                f"{trucks_taken + len(current)} routes cannot be joined into {truck.max_trucks} trucks"
            )
        current = merged
    return current


def _total_km(paths: Sequence[Sequence[StoreId]], distances: DistanceMatrix) -> int:
    return sum(path_km(path, distances) for path in paths)


def _best_relocation(
    paths: Paths, loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
) -> Paths | None:
    """The single move of one store to another route that saves the most km, if any does."""
    best: Paths | None = None
    best_km = _total_km(paths, distances)
    for source_index, source in enumerate(paths):
        for store in source:
            shortened = [stop for stop in source if stop != store]
            for target_index, target in enumerate(paths):
                if target_index == source_index:
                    continue
                for position in range(len(target) + 1):
                    extended = target[:position] + [store] + target[position:]
                    if not is_feasible_path(extended, loads, distances, truck):
                        continue
                    candidate = list(paths)
                    candidate[source_index] = shortened
                    candidate[target_index] = extended
                    candidate_km = _total_km(candidate, distances)
                    if candidate_km < best_km:
                        best, best_km = candidate, candidate_km
    return best


def _cheapest_merge(
    paths: Paths, loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
) -> Paths | None:
    """Join the two routes whose union adds the fewest km and still fits one truck."""
    best: Paths | None = None
    best_added_km: int | None = None
    for first in range(len(paths)):
        for second in range(first + 1, len(paths)):
            joined = two_opt(paths[first] + paths[second], distances)
            if not is_feasible_path(joined, loads, distances, truck):
                continue
            added_km = path_km(joined, distances) - _total_km([paths[first], paths[second]], distances)
            if best_added_km is None or added_km < best_added_km:
                others = [path for index, path in enumerate(paths) if index not in (first, second)]
                best, best_added_km = [*others, joined], added_km
    return best


def _dissolve_one_route(
    paths: Paths, loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
) -> Paths | None:
    """Try to empty one route by inserting each of its stops into the remaining routes."""
    if len(paths) < 2:
        return None
    best: Paths | None = None
    best_km: int | None = None
    for index, victim in enumerate(paths):
        targets = [list(path) for i, path in enumerate(paths) if i != index]
        # Place the largest stops first (best-fit decreasing) so tight capacities pack cleanly.
        ordered_stops = sorted(victim, key=lambda store: (-loads[store], store))
        feasible = True
        for store in ordered_stops:
            placement = _cheapest_insertion(targets, store, loads, distances, truck)
            if placement is None:
                feasible = False
                break
            target_idx, extended = placement
            targets[target_idx] = extended
        if not feasible:
            continue
        optimised = [two_opt(path, distances) for path in targets]
        km = _total_km(optimised, distances)
        if best_km is None or km < best_km:
            best, best_km = optimised, km
    return best


def _cheapest_insertion(
    targets: Paths,
    store: StoreId,
    loads: Mapping[StoreId, int],
    distances: DistanceMatrix,
    truck: TruckLimits,
) -> tuple[int, list[StoreId]] | None:
    best: tuple[int, list[StoreId]] | None = None
    best_added_km: int | None = None
    for idx, target in enumerate(targets):
        base_km = path_km(target, distances)
        for pos in range(len(target) + 1):
            candidate = target[:pos] + [store] + target[pos:]
            if not is_feasible_path(candidate, loads, distances, truck):
                continue
            added = path_km(candidate, distances) - base_km
            if best_added_km is None or added < best_added_km:
                best, best_added_km = (idx, candidate), added
    return best
