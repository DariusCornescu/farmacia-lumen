"""Restocking by need: visit a store when its shelves are about to run out, not on a calendar."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from lumen.domain import DEPOT_ID, OrderLine, ProductId, Store, StoreId, StoreOrder
from lumen.forecast import DemandModel, chance_of_selling_out
from lumen.picking import first_expired_first_out
from lumen.shelf_life import SellThroughRule
from lumen.view import NetworkView


@dataclass(frozen=True)
class NeedBasedSettings:
    # Safety stock, in standard deviations of demand over the cover period.
    safety_factor: float = 1.65
    # Days of demand a delivery should cover: more for stores that are expensive to reach.
    base_cover_days: float = 3.0
    round_trip_km_per_extra_cover_day: float = 100.0
    max_cover_days: float = 10.0
    # A store is visited once the out-of-stock episodes expected today reach this level.
    visit_risk_floor: float = 1.0
    visit_risk_per_100_km: float = 0.5
    # A store joins a truck already going nearby if it would need a visit within this many days
    # and the detour is at most this share of its own round trip.
    join_nearby_stores: bool = True
    join_lookahead_days: int = 4
    join_max_detour_share: float = 0.5


@dataclass(frozen=True)
class _ProductNeed:
    product_id: ProductId
    shelf_units: int
    wanted_units: int
    # Expected sales today, and over the days in which a store may join a nearby truck.
    demand_today: float
    demand_soon: float


@dataclass(frozen=True)
class _StoreNeed:
    store_id: StoreId
    products: tuple[_ProductNeed, ...]

    def episodes_expected_today(self) -> float:
        """Shelves expected to close empty today if nothing is delivered."""
        return sum(
            chance_of_selling_out(need.demand_today, need.shelf_units) for need in self.products
        )

    def episodes_expected_soon(self) -> float:
        """Shelves expected to run empty within the joining horizon if nothing is delivered."""
        return sum(
            chance_of_selling_out(need.demand_soon, need.shelf_units) for need in self.products
        )

    def order(self) -> StoreOrder:
        lines = tuple(OrderLine(need.product_id, need.wanted_units) for need in self.products)
        return StoreOrder(self.store_id, lines)


class NeedBasedPolicy:
    def __init__(
        self,
        estimator: DemandModel,
        sell_through: SellThroughRule,
        settings: NeedBasedSettings = NeedBasedSettings(),
    ) -> None:
        self._estimator = estimator
        self._sell_through = sell_through
        self._settings = settings

    def plan(self, view: NetworkView) -> list[StoreOrder]:
        self._estimator.learn_from_yesterday(view)
        needs = {store.id: self._store_need(view, store) for store in view.stores}
        needs = {store_id: need for store_id, need in needs.items() if need.products}
        visited = self._stores_to_visit(view, needs)
        most_urgent_first = sorted(
            visited, key=lambda store_id: (-needs[store_id].episodes_expected_today(), store_id)
        )
        return [needs[store_id].order() for store_id in most_urgent_first]

    def _store_need(self, view: NetworkView, store: Store) -> _StoreNeed:
        cover_days = self._cover_days(view, store.id)
        needs = [self._product_need(view, store.id, product.id, cover_days) for product in view.products]
        needs = [need for need in needs if need.wanted_units > 0]
        free_space = store.capacity_units - sum(
            view.store_units(store.id, product.id) for product in view.products
        )
        return _StoreNeed(store.id, _fit_into(needs, free_space))

    def _product_need(
        self, view: NetworkView, store_id: StoreId, product_id: ProductId, cover_days: float
    ) -> _ProductNeed:
        shelf_units = view.store_units(store_id, product_id)
        estimator = self._estimator
        ordinary_rate = estimator.ordinary_daily_rate(store_id, product_id)
        demand_over_cover = estimator.expected_demand(store_id, product_id, view.day, cover_days)
        target = min(
            self._target_units(demand_over_cover),
            self._shelf_limit(view, store_id, product_id, ordinary_rate),
        )
        join_horizon_days = 1 + self._settings.join_lookahead_days
        return _ProductNeed(
            product_id=product_id,
            shelf_units=shelf_units,
            wanted_units=max(0, target - shelf_units),
            demand_today=estimator.expected_demand(store_id, product_id, view.day, 1),
            demand_soon=estimator.expected_demand(store_id, product_id, view.day, join_horizon_days),
        )

    def _target_units(self, expected_demand: float) -> int:
        safety_stock = self._settings.safety_factor * math.sqrt(expected_demand)
        return max(math.ceil(expected_demand + safety_stock), self._sell_through.presence_units)

    def _shelf_limit(
        self, view: NetworkView, store_id: StoreId, product_id: ProductId, daily_rate: float
    ) -> int:
        """Most units the store can take given the longest-dated lot the depot holds."""
        depot_lots = view.depot_lots(product_id)
        if not depot_lots:
            return 0
        freshest = max(depot_lots, key=lambda held: first_expired_first_out(held.lot)).lot
        return self._sell_through.shelf_limit(daily_rate, freshest, view.day)

    def _cover_days(self, view: NetworkView, store_id: StoreId) -> float:
        settings = self._settings
        extra_days = _round_trip_km(view, store_id) / settings.round_trip_km_per_extra_cover_day
        return min(settings.base_cover_days + extra_days, settings.max_cover_days)

    def _stores_to_visit(self, view: NetworkView, needs: dict[StoreId, _StoreNeed]) -> set[StoreId]:
        visited = {
            store_id
            for store_id, need in needs.items()
            if need.episodes_expected_today() >= self._visit_threshold(view, store_id)
        }
        if not visited or not self._settings.join_nearby_stores:
            return visited
        candidates = {
            store_id
            for store_id, need in needs.items()
            if need.episodes_expected_soon() >= self._visit_threshold(view, store_id)
        }
        # A store that joins can in turn make the truck pass close to another candidate.
        while joining := self._next_to_join(view, candidates - visited, visited):
            visited.add(joining)
        return visited

    def _next_to_join(
        self, view: NetworkView, candidates: set[StoreId], visited: set[StoreId]
    ) -> StoreId | None:
        for store_id in sorted(candidates):
            detours = [
                _detour_km(view, store_id, via)
                for via in visited
                if view.truck.allows_route_km(_shared_route_km(view, via, store_id))
            ]
            if not detours:
                continue
            if min(detours) <= self._settings.join_max_detour_share * _round_trip_km(view, store_id):
                return store_id
        return None

    def _visit_threshold(self, view: NetworkView, store_id: StoreId) -> float:
        settings = self._settings
        return settings.visit_risk_floor + settings.visit_risk_per_100_km * (
            _round_trip_km(view, store_id) / 100
        )


def _fit_into(needs: list[_ProductNeed], free_space: int) -> tuple[_ProductNeed, ...]:
    """Scale the order down when it would not fit in the store, prioritising empty/at-risk shelves."""
    wanted = sum(need.wanted_units for need in needs)
    if wanted <= free_space:
        return tuple(needs)
    available = max(free_space, 0)
    if available == 0:
        return ()
    share = available / wanted
    allocated = [math.floor(need.wanted_units * share) for need in needs]
    leftover = available - sum(allocated)
    # Give remaining units one by one to the most urgent lines first so 1-unit empty shelves survive.
    by_urgency = sorted(
        range(len(needs)),
        key=lambda i: (
            -chance_of_selling_out(needs[i].demand_today, needs[i].shelf_units),
            -needs[i].demand_today,
            needs[i].product_id,
        ),
    )
    for index in by_urgency:
        if leftover == 0:
            break
        if allocated[index] < needs[index].wanted_units:
            allocated[index] += 1
            leftover -= 1
    scaled = [replace(need, wanted_units=units) for need, units in zip(needs, allocated)]
    return tuple(need for need in scaled if need.wanted_units > 0)


def _round_trip_km(view: NetworkView, store_id: StoreId) -> int:
    return 2 * view.distances.km(DEPOT_ID, store_id)


def _shared_route_km(view: NetworkView, first: StoreId, second: StoreId) -> int:
    """Km of the shortest route that serves just these two stores."""
    distances = view.distances
    return (
        distances.km(DEPOT_ID, first) + distances.km(first, second) + distances.km(second, DEPOT_ID)
    )


def _detour_km(view: NetworkView, store_id: StoreId, via: StoreId) -> int:
    """Extra km to also stop at `store_id` on a trip that already goes to `via`."""
    distances = view.distances
    return (
        distances.km(via, store_id)
        + distances.km(store_id, DEPOT_ID)
        - distances.km(via, DEPOT_ID)
    )
