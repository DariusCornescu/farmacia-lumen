"""Interface every router implements."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from lumen.domain import DEPOT_ID, DistanceMatrix, Route, RouteStop, StoreId, TruckLimits


class Router(Protocol):
    def route(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
    ) -> list[Route]:
        """Plan the trucks that carry `loads` (units per store, all positive) from the depot.

        Every unit must be delivered, every route must respect the capacity and the maximum
        route length of the truck, and there may be no more routes than trucks. The simulator
        checks all of this and computes the km itself from the stops. A router raises
        `FleetTooSmallError` when the loads do not fit in the fleet.
        """
        ...


class FleetTooSmallError(ValueError):
    """The loads cannot be delivered with the trucks available today."""


def is_feasible_path(
    stops: Sequence[StoreId],
    loads: Mapping[StoreId, int],
    distances: DistanceMatrix,
    truck: TruckLimits,
) -> bool:
    """One truck can serve these stops in this order within its capacity and route length."""
    if sum(loads[store_id] for store_id in stops) > truck.capacity_units:
        return False
    return truck.allows_route_km(path_km(stops, distances))


def split_off_full_trucks(
    loads: Mapping[StoreId, int], truck_capacity_units: int
) -> tuple[list[Route], dict[StoreId, int]]:
    """Send every full truckload straight to its store and return what is left to route.

    After this every remaining load fits in one truck, which is what the route builders assume.
    """
    direct_trips: list[Route] = []
    remaining: dict[StoreId, int] = {}
    for store_id, units in loads.items():
        full_trucks, leftover = divmod(units, truck_capacity_units)
        direct_trips.extend(
            Route((RouteStop(store_id, truck_capacity_units),)) for _ in range(full_trucks)
        )
        if leftover > 0:
            remaining[store_id] = leftover
    return direct_trips, remaining


def path_km(stops: Sequence[StoreId], distances: DistanceMatrix) -> int:
    """Km of depot -> stops in order -> depot."""
    path = [DEPOT_ID, *stops, DEPOT_ID]
    return sum(distances.km(origin, destination) for origin, destination in zip(path, path[1:]))


def as_routes(paths: Sequence[Sequence[StoreId]], loads: Mapping[StoreId, int]) -> list[Route]:
    return [Route(tuple(RouteStop(store_id, loads[store_id]) for store_id in path)) for path in paths]
