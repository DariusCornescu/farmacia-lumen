"""Core value types shared by the simulator, the policies and the routers."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date

ProductId = int
StoreId = int
LotId = int
LocationId = int

DEPOT_ID: LocationId = 0


@dataclass(frozen=True)
class Product:
    id: ProductId
    name: str
    shelf_life_days: int
    units_per_case: int


@dataclass(frozen=True)
class Store:
    id: StoreId
    name: str
    capacity_units: int


@dataclass(frozen=True)
class Lot:
    id: LotId
    product_id: ProductId
    depot_entry: date
    expiry: date

    def is_expired_on(self, day: date) -> bool:
        """A lot can still be sold on its expiry date and is scrapped the morning after."""
        return self.expiry < day


@dataclass(frozen=True)
class LotQuantity:
    lot: Lot
    units: int


# Sort key deciding which lot leaves a location first.
LotOrder = Callable[[Lot], tuple[date, LotId]]


@dataclass(frozen=True)
class Promotion:
    id: int
    name: str
    kind: str
    value: float
    start: date
    end: date
    product_ids: frozenset[ProductId]

    def is_active_on(self, day: date) -> bool:
        return self.start <= day <= self.end


@dataclass(frozen=True)
class OrderLine:
    product_id: ProductId
    units: int


@dataclass(frozen=True)
class StoreOrder:
    """What a policy asks the depot to send to one store today."""

    store_id: StoreId
    lines: tuple[OrderLine, ...]


@dataclass(frozen=True)
class DeliveryLine:
    product_id: ProductId
    requested: int
    picked: tuple[LotQuantity, ...]

    @property
    def sent(self) -> int:
        return sum(pick.units for pick in self.picked)


@dataclass(frozen=True)
class Delivery:
    """What the depot actually shipped to one store today."""

    store_id: StoreId
    lines: tuple[DeliveryLine, ...]

    @property
    def units(self) -> int:
        return sum(line.sent for line in self.lines)


@dataclass(frozen=True)
class RouteStop:
    store_id: StoreId
    units: int


@dataclass(frozen=True)
class Route:
    """One truck: depot, then the stops in order, then back to the depot."""

    stops: tuple[RouteStop, ...]

    @property
    def units(self) -> int:
        return sum(stop.units for stop in self.stops)


@dataclass(frozen=True)
class TruckLimits:
    """What one truck may do in a day."""

    capacity_units: int
    # Longest depot-to-depot route allowed, or None when route length is not limited.
    max_route_km: int | None = None
    # Trucks available per day, each driving one route, or None for an unlimited fleet.
    max_trucks: int | None = None

    def allows_route_km(self, km: int) -> bool:
        return self.max_route_km is None or km <= self.max_route_km

    def allows_trucks(self, trucks: int) -> bool:
        return self.max_trucks is None or trucks <= self.max_trucks


class DistanceMatrix:
    """Road distances in km between locations. The depot is `DEPOT_ID`."""

    def __init__(self, km_by_pair: Mapping[tuple[LocationId, LocationId], int]) -> None:
        self._km_by_pair = dict(km_by_pair)

    def km(self, origin: LocationId, destination: LocationId) -> int:
        if origin == destination:
            return 0
        return self._km_by_pair[(origin, destination)]

    def route_km(self, route: Route) -> int:
        path = [DEPOT_ID, *(stop.store_id for stop in route.stops), DEPOT_ID]
        return sum(self.km(origin, destination) for origin, destination in zip(path, path[1:]))
