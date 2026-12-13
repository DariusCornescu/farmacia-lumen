"""Day loop: scrap, supplier receipt, restock decision, routing, delivery, sales."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from lumen.domain import (
    DEPOT_ID,
    Delivery,
    DistanceMatrix,
    LotOrder,
    LotQuantity,
    Route,
    StoreId,
    StoreOrder,
    TruckLimits,
)
from lumen.events import SimulationObserver
from lumen.inventory import LotStock
from lumen.picking import (
    Allocator,
    LotOrderAllocator,
    first_expired_first_out,
    first_in_first_out,
)
from lumen.policies.base import RestockPolicy
from lumen.routing.base import FleetTooSmallError, Router
from lumen.scenario import Scenario
from lumen.view import NetworkView, SalesHistory


@dataclass(frozen=True)
class _Shipment:
    """What left the depot today, and the depot snapshots before and after shipping."""

    depot_before: LotStock
    depot_after: LotStock
    deliveries: list[Delivery]
    routes: list[Route]


class Simulator:
    def __init__(
        self,
        scenario: Scenario,
        policy: RestockPolicy,
        router: Router,
        allocator: Allocator | None = None,
        shelf_lot_order: LotOrder = first_expired_first_out,
        max_route_km: int | None = None,
        max_trucks: int | None = None,
        observers: Sequence[SimulationObserver] = (),
    ) -> None:
        self._scenario = scenario
        self._policy = policy
        self._router = router
        self._allocator = allocator or LotOrderAllocator(first_in_first_out)
        self._shelf_lot_order = shelf_lot_order
        self._truck = TruckLimits(scenario.truck_capacity_units, max_route_km, max_trucks)
        self._observers = tuple(observers)
        self._sales = SalesHistory()
        self._depot = _stock_from(scenario.opening_depot_stock)
        self._stores: dict[StoreId, LotStock] = {
            store.id: _stock_from(scenario.opening_store_stock.get(store.id, ()))
            for store in scenario.stores
        }

    def run(self) -> None:
        for day_index, day in enumerate(self._scenario.days()):
            self._run_day(day_index, day)

    def _run_day(self, day_index: int, day: date) -> None:
        self._scrap_expired(day)
        self._receive_from_suppliers(day)
        view = self._view(day_index, day)

        orders = self._policy.plan(view)
        self._check_orders(orders)
        self._notify("on_orders_planned", view, orders)

        deliveries, routes = self._dispatch(orders, view)
        for route in routes:
            self._notify("on_route_driven", day, route, self._scenario.distances.route_km(route))
        self._unload(day, deliveries)

        self._sell(day)
        self._record_empty_shelves(day)
        self._notify("on_day_closed", view)

    def _scrap_expired(self, day: date) -> None:
        locations: dict[int, LotStock] = {DEPOT_ID: self._depot, **self._stores}
        for location_id, stock in locations.items():
            for scrapped in stock.remove_expired(day):
                self._notify("on_expired_scrapped", day, location_id, scrapped)

    def _receive_from_suppliers(self, day: date) -> None:
        for received in self._scenario.supplier_receipts.get(day, ()):
            self._depot.add(received.lot, received.units)

    def _dispatch(
        self, orders: Sequence[StoreOrder], view: NetworkView
    ) -> tuple[list[Delivery], list[Route]]:
        """Ship the orders, or the most urgent ones that fit when the fleet is too small.

        Orders are listed most urgent first. The least urgent are set aside until the rest fits
        in the trucks available, then each one set aside is given another chance, since a store
        on the way of a truck that leaves anyway costs no extra truck.
        """
        kept = list(orders)
        set_aside: list[StoreOrder] = []
        shipped = self._try_to_ship(kept, view)
        while shipped is None:
            set_aside.append(kept.pop())
            shipped = self._try_to_ship(kept, view)
        for order in reversed(set_aside):
            self._undo(shipped)
            with_order = [kept_order for kept_order in orders if kept_order in kept or kept_order is order]
            retried = self._try_to_ship(with_order, view)
            if retried is None:
                # Restore the already-validated `shipped` depot state without re-running routing.
                self._depot.restore(shipped.depot_after)
                continue
            kept, shipped = with_order, retried
        assert shipped is not None
        return shipped.deliveries, shipped.routes

    def _try_to_ship(self, orders: Sequence[StoreOrder], view: NetworkView) -> _Shipment | None:
        """Allocate and route `orders`. Leaves the depot untouched and returns None if they do
        not fit in the fleet."""
        depot_before = self._depot.snapshot()
        deliveries = self._allocator.allocate(self._depot, orders, view)
        loads = {delivery.store_id: delivery.units for delivery in deliveries if delivery.units > 0}
        if not loads:
            return _Shipment(depot_before, self._depot.snapshot(), deliveries, [])
        distances = self._scenario.distances
        try:
            routes = self._router.route(loads, distances, self._truck)
        except FleetTooSmallError:
            self._depot.restore(depot_before)
            return None
        _check_routes(routes, loads, distances, self._truck)
        return _Shipment(depot_before, self._depot.snapshot(), deliveries, routes)

    def _undo(self, shipment: _Shipment | None) -> None:
        if shipment is not None:
            self._depot.restore(shipment.depot_before)

    def _unload(self, day: date, deliveries: Sequence[Delivery]) -> None:
        for delivery in deliveries:
            shelf = self._stores[delivery.store_id]
            for line in delivery.lines:
                for pick in line.picked:
                    shelf.add(pick.lot, pick.units)
            self._notify("on_delivered", day, delivery)

    def _sell(self, day: date) -> None:
        for store in self._scenario.stores:
            shelf = self._stores[store.id]
            for product in self._scenario.products:
                demand = self._scenario.demand.units(day, store.id, product.id)
                if demand == 0:
                    continue
                taken = shelf.take(product.id, demand, self._shelf_lot_order)
                sold = sum(pick.units for pick in taken)
                self._sales.record(day, store.id, product.id, sold)
                self._notify("on_sold", day, store.id, product.id, demand, sold)

    def _record_empty_shelves(self, day: date) -> None:
        for store in self._scenario.stores:
            shelf = self._stores[store.id]
            for product in self._scenario.products:
                if shelf.on_hand(product.id) == 0:
                    self._sales.record_empty_shelf(day, store.id, product.id)

    def _view(self, day_index: int, day: date) -> NetworkView:
        scenario = self._scenario
        return NetworkView(
            day=day,
            day_index=day_index,
            products=scenario.products,
            stores=scenario.stores,
            distances=scenario.distances,
            truck=self._truck,
            promotions=scenario.promotions,
            depot=self._depot,
            store_stock=self._stores,
            sales=self._sales,
        )

    def _check_orders(self, orders: Sequence[StoreOrder]) -> None:
        store_ids = [order.store_id for order in orders]
        if len(store_ids) != len(set(store_ids)):
            raise ValueError(f"policy returned more than one order for a store: {store_ids}")
        unknown = set(store_ids) - set(self._stores)
        if unknown:
            raise ValueError(f"policy ordered for unknown stores: {sorted(unknown)}")
        known_products = {product.id for product in self._scenario.products}
        for order in orders:
            product_ids = [line.product_id for line in order.lines]
            if len(product_ids) != len(set(product_ids)):
                raise ValueError(f"policy returned duplicate product lines for store {order.store_id}")
            unknown_products = set(product_ids) - known_products
            if unknown_products:
                raise ValueError(f"policy ordered unknown products: {sorted(unknown_products)}")
        if any(line.units <= 0 for order in orders for line in order.lines):
            raise ValueError("policy returned an order line with a non-positive quantity")

    def _notify(self, event: str, *args: object) -> None:
        for observer in self._observers:
            getattr(observer, event)(*args)


def _stock_from(opening: Sequence[LotQuantity]) -> LotStock:
    stock = LotStock()
    for held in opening:
        stock.add(held.lot, held.units)
    return stock


def _check_routes(
    routes: Sequence[Route],
    loads: Mapping[StoreId, int],
    distances: DistanceMatrix,
    truck: TruckLimits,
) -> None:
    overloaded = [route for route in routes if route.units > truck.capacity_units]
    if overloaded:
        raise ValueError(f"router overloaded a truck: {overloaded[0]}")
    if not truck.allows_trucks(len(routes)):
        raise ValueError(f"router used {len(routes)} trucks, the fleet has {truck.max_trucks}")
    too_long = [route for route in routes if not truck.allows_route_km(distances.route_km(route))]
    if too_long:
        raise ValueError(
            f"router planned a route longer than {truck.max_route_km} km: {too_long[0]}"
        )
    delivered: Counter[StoreId] = Counter()
    for route in routes:
        for stop in route.stops:
            delivered[stop.store_id] += stop.units
    if dict(delivered) != dict(loads):
        raise ValueError(f"router delivered {dict(delivered)} but the loads were {dict(loads)}")
