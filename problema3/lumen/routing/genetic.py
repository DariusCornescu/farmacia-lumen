"""Genetic algorithm for the daily routing problem.

A chromosome is an order of all stores. It is cut into truck routes in the cheapest possible way
that respects capacity and route length, so every chromosome decodes to a valid plan. With
`local_search` on, some children are improved before they join the population (a memetic
algorithm).
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from lumen.domain import DistanceMatrix, Route, StoreId, TruckLimits
from lumen.routing.base import (
    as_routes,
    check_direct_trips,
    check_reachable_stores,
    path_km,
    split_off_full_trucks,
)
from lumen.routing.local_search import Paths, improve_routes, merge_into_fleet

Chromosome = tuple[StoreId, ...]


@dataclass(frozen=True)
class GeneticSettings:
    population: int = 30
    generations: int = 100
    # Stop early when the best plan has not improved for this many generations.
    patience: int = 30
    elite: int = 2
    tournament_size: int = 3
    mutation_chance: float = 0.2
    local_search: bool = False
    # Share of children improved by local search when it is on.
    local_search_chance: float = 0.2
    seed: int = 42


class GeneticRouter:
    def __init__(self, settings: GeneticSettings = GeneticSettings()) -> None:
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
        paths = _Evolution(remaining, distances, truck, self._settings).run()
        if self._settings.local_search:
            paths = improve_routes(paths, remaining, distances, truck)
        paths = merge_into_fleet(paths, remaining, distances, truck, trucks_taken=len(direct_trips))
        return direct_trips + as_routes(paths, remaining)


class _Evolution:
    def __init__(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
        settings: GeneticSettings,
    ) -> None:
        self._loads = loads
        self._distances = distances
        self._truck = truck
        self._settings = settings
        self._random = random.Random(settings.seed)
        self._decoded: dict[Chromosome, tuple[int, Paths]] = {}

    def run(self) -> Paths:
        stores = sorted(self._loads)
        if len(stores) < 3:
            return self._decode(tuple(stores))[1]
        population = [self._shuffled(stores) for _ in range(self._settings.population)]
        best = min(population, key=self._km)
        stale_generations = 0
        for _ in range(self._settings.generations):
            population = self._next_generation(population)
            champion = min(population, key=self._km)
            if self._km(champion) < self._km(best):
                best, stale_generations = champion, 0
                continue
            stale_generations += 1
            if stale_generations >= self._settings.patience:
                break
        return self._decode(best)[1]

    def _next_generation(self, population: list[Chromosome]) -> list[Chromosome]:
        settings = self._settings
        ranked = sorted(population, key=self._km)
        children = ranked[: settings.elite]
        while len(children) < settings.population:
            child = self._crossover(self._pick_parent(population), self._pick_parent(population))
            if self._random.random() < settings.mutation_chance:
                child = self._mutate(child)
            if settings.local_search and self._random.random() < settings.local_search_chance:
                child = self._educate(child)
            children.append(child)
        return children

    def _pick_parent(self, population: list[Chromosome]) -> Chromosome:
        contenders = self._random.sample(population, self._settings.tournament_size)
        return min(contenders, key=self._km)

    def _crossover(self, mother: Chromosome, father: Chromosome) -> Chromosome:
        """Order crossover: keep a slice of the mother, fill the rest in the father's order."""
        start, end = sorted(self._random.sample(range(len(mother) + 1), 2))
        kept = mother[start:end]
        rest = [store for store in father if store not in kept]
        return tuple(rest[:start]) + kept + tuple(rest[start:])

    def _mutate(self, chromosome: Chromosome) -> Chromosome:
        """Reverse a random stretch of the order."""
        start, end = sorted(self._random.sample(range(len(chromosome) + 1), 2))
        return chromosome[:start] + chromosome[start:end][::-1] + chromosome[end:]

    def _educate(self, chromosome: Chromosome) -> Chromosome:
        paths = improve_routes(self._decode(chromosome)[1], self._loads, self._distances, self._truck)
        return tuple(store for path in paths for store in path)

    def _shuffled(self, stores: Sequence[StoreId]) -> Chromosome:
        order = list(stores)
        self._random.shuffle(order)
        return tuple(order)

    def _km(self, chromosome: Chromosome) -> int:
        return self._decode(chromosome)[0]

    def _decode(self, chromosome: Chromosome) -> tuple[int, Paths]:
        if chromosome not in self._decoded:
            self._decoded[chromosome] = _split(chromosome, self._loads, self._distances, self._truck)
        return self._decoded[chromosome]


def _split(
    order: Chromosome, loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
) -> tuple[int, Paths]:
    """Cut `order` into consecutive truck routes with the smallest total km."""
    count = len(order)
    unreachable = float("inf")
    best_km: list[float] = [0.0] + [unreachable] * count
    route_start = [0] * (count + 1)
    for start in range(count):
        if best_km[start] == unreachable:
            continue
        units = 0
        for end in range(start + 1, count + 1):
            units += loads[order[end - 1]]
            km = path_km(order[start:end], distances)
            # A longer stretch only carries more and drives further, so stop at the first misfit.
            if units > truck.capacity_units or not truck.allows_route_km(km):
                break
            if best_km[start] + km < best_km[end]:
                best_km[end] = best_km[start] + km
                route_start[end] = start
    if best_km[count] == unreachable:
        raise ValueError(f"no truck can reach some of the stores {sorted(order)} within its limits")

    paths: Paths = []
    end = count
    while end > 0:
        start = route_start[end]
        paths.append(list(order[start:end]))
        end = start
    return int(best_km[count]), paths[::-1]
