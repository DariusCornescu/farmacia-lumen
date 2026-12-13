"""Measure how far a router is from the optimum while it does the real routing."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from lumen.domain import DistanceMatrix, Route, StoreId, TruckLimits
from lumen.routing.base import Router
from lumen.routing.exact import TooManyStoresError


@dataclass
class OptimalityGap:
    days_compared: int = 0
    days_skipped: int = 0
    days_at_optimum: int = 0
    router_km: int = 0
    optimal_km: int = 0
    worst_day_gap: float = 0.0

    @property
    def gap(self) -> float:
        """Extra km over the optimum, as a fraction, on the days that could be compared."""
        if self.optimal_km == 0:
            return 0.0
        return self.router_km / self.optimal_km - 1


class RouterWithReference:
    """Routes with `router` and, on the side, solves the same day with `reference`."""

    def __init__(self, router: Router, reference: Router) -> None:
        self._router = router
        self._reference = reference
        self.gap = OptimalityGap()

    def route(
        self,
        loads: Mapping[StoreId, int],
        distances: DistanceMatrix,
        truck: TruckLimits,
    ) -> list[Route]:
        routes = self._router.route(loads, distances, truck)
        try:
            optimal = self._reference.route(loads, distances, truck)
        except TooManyStoresError:
            self.gap.days_skipped += 1
            return routes
        self._record(_total_km(routes, distances), _total_km(optimal, distances))
        return routes

    def _record(self, router_km: int, optimal_km: int) -> None:
        self.gap.days_compared += 1
        self.gap.router_km += router_km
        self.gap.optimal_km += optimal_km
        if router_km == optimal_km:
            self.gap.days_at_optimum += 1
        if optimal_km > 0:
            self.gap.worst_day_gap = max(self.gap.worst_day_gap, router_km / optimal_km - 1)


def _total_km(routes: list[Route], distances: DistanceMatrix) -> int:
    return sum(distances.route_km(route) for route in routes)
