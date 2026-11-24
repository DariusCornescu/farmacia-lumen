"""The numbers a restocking policy is judged on."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from lumen.domain import DEPOT_ID, Delivery, LocationId, LotQuantity, ProductId, Route, StoreId
from lumen.events import SimulationObserver
from lumen.view import NetworkView


@dataclass
class Metrics:
    out_of_stock_episodes: int = 0
    km_driven: int = 0
    trips: int = 0
    longest_route_km: int = 0
    most_trucks_in_a_day: int = 0
    expired_units_depot: int = 0
    expired_units_stores: int = 0
    lost_sales_units: int = 0
    units_delivered: int = 0
    units_sold: int = 0

    @property
    def expired_units(self) -> int:
        return self.expired_units_depot + self.expired_units_stores


class MetricsCollector(SimulationObserver):
    def __init__(self) -> None:
        self.metrics = Metrics()
        self._trucks_today = 0

    def on_expired_scrapped(self, day: date, location_id: LocationId, scrapped: LotQuantity) -> None:
        if location_id == DEPOT_ID:
            self.metrics.expired_units_depot += scrapped.units
            return
        self.metrics.expired_units_stores += scrapped.units

    def on_delivered(self, day: date, delivery: Delivery) -> None:
        self.metrics.units_delivered += delivery.units

    def on_route_driven(self, day: date, route: Route, km: int) -> None:
        self.metrics.trips += 1
        self.metrics.km_driven += km
        self.metrics.longest_route_km = max(self.metrics.longest_route_km, km)
        self._trucks_today += 1
        self.metrics.most_trucks_in_a_day = max(self.metrics.most_trucks_in_a_day, self._trucks_today)

    def on_sold(
        self, day: date, store_id: StoreId, product_id: ProductId, demand: int, sold: int
    ) -> None:
        self.metrics.units_sold += sold
        self.metrics.lost_sales_units += demand - sold

    def on_day_closed(self, view: NetworkView) -> None:
        self._trucks_today = 0
        # An episode is one store, one product, one day that ends with an empty shelf.
        self.metrics.out_of_stock_episodes += sum(
            1
            for store in view.stores
            for product in view.products
            if view.store_units(store.id, product.id) == 0
        )


def format_report(title: str, metrics: Metrics) -> str:
    rows = [
        ("Out-of-stock episodes", metrics.out_of_stock_episodes),
        ("Km driven", metrics.km_driven),
        ("Trips", metrics.trips),
        ("Longest route, km", metrics.longest_route_km),
        ("Most trucks in a day", metrics.most_trucks_in_a_day),
        ("Expired units, total", metrics.expired_units),
        ("  at the depot", metrics.expired_units_depot),
        ("  in stores", metrics.expired_units_stores),
        ("Lost sales, units", metrics.lost_sales_units),
        ("Units delivered", metrics.units_delivered),
        ("Units sold", metrics.units_sold),
    ]
    lines = [title, "-" * len(title)]
    lines.extend(f"{label:<24}{value:>12,}" for label, value in rows)
    return "\n".join(lines)
