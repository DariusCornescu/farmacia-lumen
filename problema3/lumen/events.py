"""Hooks the simulator calls so metrics and verification stay out of the day loop."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from lumen.domain import Delivery, LocationId, LotQuantity, ProductId, Route, StoreId, StoreOrder
from lumen.view import NetworkView


class SimulationObserver:
    """Base observer with no-op hooks. Subclasses override the events they care about."""

    def on_expired_scrapped(self, day: date, location_id: LocationId, scrapped: LotQuantity) -> None:
        pass

    def on_orders_planned(self, view: NetworkView, orders: Sequence[StoreOrder]) -> None:
        pass

    def on_delivered(self, day: date, delivery: Delivery) -> None:
        pass

    def on_route_driven(self, day: date, route: Route, km: int) -> None:
        pass

    def on_sold(
        self, day: date, store_id: StoreId, product_id: ProductId, demand: int, sold: int
    ) -> None:
        pass

    def on_day_closed(self, view: NetworkView) -> None:
        pass
