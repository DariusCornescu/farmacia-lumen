"""Read-only picture of the network that policies and observers are allowed to see."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta

from lumen.domain import (
    DistanceMatrix,
    LotQuantity,
    Product,
    ProductId,
    Promotion,
    Store,
    StoreId,
    TruckLimits,
)
from lumen.inventory import LotStock


class SalesHistory:
    """Units actually sold so far in this simulation run, and the days a shelf closed empty."""

    def __init__(self) -> None:
        self._units: dict[tuple[StoreId, ProductId, date], int] = {}
        self._closed_empty: set[tuple[StoreId, ProductId, date]] = set()

    def record(self, day: date, store_id: StoreId, product_id: ProductId, units: int) -> None:
        if units > 0:
            self._units[(store_id, product_id, day)] = units

    def record_empty_shelf(self, day: date, store_id: StoreId, product_id: ProductId) -> None:
        self._closed_empty.add((store_id, product_id, day))

    def units_sold_on(self, day: date, store_id: StoreId, product_id: ProductId) -> int:
        return self._units.get((store_id, product_id, day), 0)

    def shelf_closed_empty_on(self, day: date, store_id: StoreId, product_id: ProductId) -> bool:
        return (store_id, product_id, day) in self._closed_empty


class NetworkView:
    """State of the network at one moment of one day.

    It exposes stock and past sales only. Future demand is not reachable from here, so a policy
    cannot peek ahead by accident.
    """

    def __init__(
        self,
        day: date,
        day_index: int,
        products: tuple[Product, ...],
        stores: tuple[Store, ...],
        distances: DistanceMatrix,
        truck: TruckLimits,
        promotions: tuple[Promotion, ...],
        depot: LotStock,
        store_stock: Mapping[StoreId, LotStock],
        sales: SalesHistory,
    ) -> None:
        self.day = day
        self.day_index = day_index
        self.products = products
        self.stores = stores
        self.distances = distances
        self.truck = truck
        self.promotions = promotions
        self._depot = depot
        self._store_stock = store_stock
        self._sales = sales

    def store_units(self, store_id: StoreId, product_id: ProductId) -> int:
        return self._store_stock[store_id].on_hand(product_id)

    def store_lots(self, store_id: StoreId, product_id: ProductId) -> tuple[LotQuantity, ...]:
        return self._store_stock[store_id].lots(product_id)

    def depot_units(self, product_id: ProductId) -> int:
        return self._depot.on_hand(product_id)

    def depot_lots(self, product_id: ProductId) -> tuple[LotQuantity, ...]:
        return self._depot.lots(product_id)

    def units_sold_on(self, day: date, store_id: StoreId, product_id: ProductId) -> int:
        return self._sales.units_sold_on(day, store_id, product_id)

    def shelf_closed_empty_on(self, day: date, store_id: StoreId, product_id: ProductId) -> bool:
        """True when the shelf ended that day with no stock, so its sales understate demand."""
        return self._sales.shelf_closed_empty_on(day, store_id, product_id)

    def units_sold_in_last(self, days: int, store_id: StoreId, product_id: ProductId) -> int:
        """Units sold over the `days` days before today (today's sales have not happened yet)."""
        past_days = (self.day - timedelta(days=offset) for offset in range(1, days + 1))
        return sum(self._sales.units_sold_on(day, store_id, product_id) for day in past_days)
