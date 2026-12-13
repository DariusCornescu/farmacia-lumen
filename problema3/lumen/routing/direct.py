"""Baseline routing: every store gets its own depot -> store -> depot trip."""

from __future__ import annotations

from collections.abc import Mapping

from lumen.domain import DistanceMatrix, Route, RouteStop, StoreId, TruckLimits
from lumen.routing.base import FleetTooSmallError, check_reachable_stores


class DirectRouter:
    def route(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
    ) -> list[Route]:
        check_reachable_stores(loads, distances, truck)
        routes: list[Route] = []
        for store_id in sorted(loads):
            routes.extend(_trips_for_store(store_id, loads[store_id], truck.capacity_units))
        if not truck.allows_trucks(len(routes)):
            raise FleetTooSmallError(f"{len(routes)} separate trips, {truck.max_trucks} trucks")
        return routes


def _trips_for_store(store_id: StoreId, units: int, truck_capacity_units: int) -> list[Route]:
    """One trip, or several full trucks plus a remainder when the load exceeds one truck."""
    trips: list[Route] = []
    remaining = units
    while remaining > 0:
        carried = min(remaining, truck_capacity_units)
        trips.append(Route((RouteStop(store_id, carried),)))
        remaining -= carried
    return trips
