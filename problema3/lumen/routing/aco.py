"""Ant colony optimisation for the daily capacitated routing problem.

Each ant leaves the depot and builds truck routes stop by stop. The next stop is drawn with
probability proportional to pheromone^alpha * attractiveness^beta, where attractiveness is the
km saved by chaining two stores instead of serving each with its own round trip
(d(depot, i) + d(depot, j) - d(i, j)). Pheromone evaporates every iteration, is reinforced along
the best solution found so far and is kept between two limits so the colony cannot lock onto a
single route too early (max-min ant system). The best solution gets a 2-opt pass at the end.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from lumen.domain import DEPOT_ID, DistanceMatrix, LocationId, Route, StoreId, TruckLimits
from lumen.routing.base import (
    as_routes,
    check_direct_trips,
    check_reachable_stores,
    path_km,
    split_off_full_trucks,
)
from lumen.routing.local_search import merge_into_fleet, two_opt

Paths = list[list[StoreId]]


@dataclass(frozen=True)
class AcoSettings:
    ants: int = 10
    iterations: int = 50
    pheromone_weight: float = 1.0  # alpha
    attractiveness_weight: float = 2.0  # beta
    evaporation: float = 0.1  # rho
    seed: int = 42


class AcoRouter:
    def __init__(self, settings: AcoSettings = AcoSettings()) -> None:
        self._settings = settings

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
        colony = _Colony(remaining, distances, truck, self._settings)
        paths = [two_opt(path, distances) for path in colony.search()]
        paths = merge_into_fleet(paths, remaining, distances, truck, trucks_taken=len(direct_trips))
        return direct_trips + as_routes(paths, remaining)


class _Colony:
    def __init__(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
        settings: AcoSettings,
    ) -> None:
        self._loads = loads
        self._distances = distances
        self._truck = truck
        self._settings = settings
        # A fresh generator per problem keeps every day reproducible on its own.
        self._random = random.Random(settings.seed)
        self._stores = sorted(loads)
        self._attractiveness = self._build_attractiveness()
        self._pheromone: dict[tuple[LocationId, LocationId], float] = {}
        self._pheromone_min = 0.0
        self._pheromone_max = 0.0

    def search(self) -> Paths:
        best = self._build_solution(use_pheromone=False)
        best_km = self._total_km(best)
        if best_km == 0:
            return best
        self._set_pheromone_limits(best_km)
        self._pheromone = {edge: self._pheromone_max for edge in self._attractiveness}

        for _ in range(self._settings.iterations):
            for _ in range(self._settings.ants):
                solution = self._build_solution(use_pheromone=True)
                km = self._total_km(solution)
                if km < best_km:
                    best, best_km = solution, km
                    self._set_pheromone_limits(best_km)
            self._evaporate()
            self._reinforce(best, best_km)
        return best

    def _build_attractiveness(self) -> dict[tuple[LocationId, LocationId], float]:
        km = self._distances.km
        attractiveness: dict[tuple[LocationId, LocationId], float] = {}
        for origin in self._stores:
            # A new route starts best at a far store: nearer ones can be picked up on the way.
            attractiveness[(DEPOT_ID, origin)] = max(float(km(DEPOT_ID, origin)), 1.0)
            # Going back to the depot saves nothing, so it gets the smallest positive value.
            attractiveness[(origin, DEPOT_ID)] = 1.0
            for destination in self._stores:
                if destination == origin:
                    continue
                saving = km(DEPOT_ID, origin) + km(DEPOT_ID, destination) - km(origin, destination)
                attractiveness[(origin, destination)] = max(float(saving), 0.0) + 1.0
        return attractiveness

    def _build_solution(self, use_pheromone: bool) -> Paths:
        unvisited = set(self._stores)
        paths: Paths = []
        current_path: list[StoreId] = []
        position: LocationId = DEPOT_ID
        free_capacity = self._truck.capacity_units
        km_so_far = 0
        while unvisited:
            options: list[LocationId] = [
                store
                for store in sorted(unvisited)
                if self._can_add(store, position, free_capacity, km_so_far)
            ]
            if position != DEPOT_ID:
                options.append(DEPOT_ID)
            if not options:
                raise ValueError(f"no truck can reach stores {sorted(unvisited)} within its limits")
            choice = self._choose(position, options, use_pheromone)
            if choice == DEPOT_ID:
                paths.append(current_path)
                current_path, position = [], DEPOT_ID
                free_capacity, km_so_far = self._truck.capacity_units, 0
                continue
            current_path.append(choice)
            unvisited.remove(choice)
            free_capacity -= self._loads[choice]
            km_so_far += self._distances.km(position, choice)
            position = choice
        paths.append(current_path)
        return paths

    def _can_add(
        self, store: StoreId, position: LocationId, free_capacity: int, km_so_far: int
    ) -> bool:
        """The load fits and the truck can still get back to the depot within its route limit."""
        if self._loads[store] > free_capacity:
            return False
        km_with_return = (
            km_so_far + self._distances.km(position, store) + self._distances.km(store, DEPOT_ID)
        )
        return self._truck.allows_route_km(km_with_return)

    def _choose(
        self, position: LocationId, options: Sequence[LocationId], use_pheromone: bool
    ) -> LocationId:
        settings = self._settings
        weights = []
        for option in options:
            edge = (position, option)
            pheromone = self._pheromone[edge] if use_pheromone else 1.0
            weights.append(
                pheromone**settings.pheromone_weight
                * self._attractiveness[edge] ** settings.attractiveness_weight
            )
        return self._random.choices(options, weights=weights)[0]

    def _total_km(self, paths: Paths) -> int:
        return sum(path_km(path, self._distances) for path in paths)

    def _set_pheromone_limits(self, best_km: int) -> None:
        self._pheromone_max = 1.0 / (self._settings.evaporation * best_km)
        self._pheromone_min = self._pheromone_max / (2 * len(self._stores))

    def _evaporate(self) -> None:
        keep = 1.0 - self._settings.evaporation
        for edge in self._pheromone:
            self._pheromone[edge] = max(self._pheromone[edge] * keep, self._pheromone_min)

    def _reinforce(self, paths: Paths, km: int) -> None:
        if km <= 0:
            return
        for path in paths:
            locations = [DEPOT_ID, *path, DEPOT_ID]
            for edge in zip(locations, locations[1:]):
                self._pheromone[edge] = min(self._pheromone[edge] + 1.0 / km, self._pheromone_max)
