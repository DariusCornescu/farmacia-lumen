import unittest
from collections.abc import Mapping
from datetime import date

from lumen.domain import (
    DistanceMatrix,
    Lot,
    LotQuantity,
    OrderLine,
    Product,
    Route,
    RouteStop,
    Store,
    StoreId,
    StoreOrder,
    TruckLimits,
)
from lumen.metrics import Metrics, MetricsCollector
from lumen.routing.direct import DirectRouter
from lumen.routing.exact import ExactRouter
from lumen.scenario import RecordedSalesDemand, Scenario
from lumen.simulator import Simulator
from lumen.view import NetworkView

FIRST_DAY = date(2025, 1, 1)
SECOND_DAY = date(2025, 1, 2)
THIRD_DAY = date(2025, 1, 3)
PRODUCT = Product(id=1, name="Test syrup", shelf_life_days=30, units_per_case=6)
STORE = Store(id=1, name="Test pharmacy", capacity_units=100)
FRESH_LOT = Lot(id=1, product_id=1, depot_entry=date(2024, 12, 1), expiry=date(2025, 6, 1))
EXPIRING_LOT = Lot(id=2, product_id=1, depot_entry=date(2024, 12, 2), expiry=FIRST_DAY)
DISTANCES = DistanceMatrix({(0, 1): 50, (1, 0): 50})


class FixedOrdersPolicy:
    """Sends the same quantity to the store on the listed days."""

    def __init__(self, units_by_day: Mapping[date, int]) -> None:
        self._units_by_day = units_by_day

    def plan(self, view: NetworkView) -> list[StoreOrder]:
        units = self._units_by_day.get(view.day, 0)
        if units == 0:
            return []
        return [StoreOrder(STORE.id, (OrderLine(PRODUCT.id, units),))]


class ForgetfulRouter:
    """Broken router that plans no trucks at all."""

    def route(
        self, loads: Mapping[StoreId, int], distances: DistanceMatrix, truck: TruckLimits
    ) -> list[Route]:
        return []


def scenario(
    depot: tuple[LotQuantity, ...],
    store: tuple[LotQuantity, ...],
    demand: Mapping[date, int],
) -> Scenario:
    return Scenario(
        first_day=FIRST_DAY,
        last_day=THIRD_DAY,
        products=(PRODUCT,),
        stores=(STORE,),
        distances=DISTANCES,
        truck_capacity_units=1200,
        opening_depot_stock=depot,
        opening_store_stock={STORE.id: store},
        supplier_receipts={},
        promotions=(),
        demand=RecordedSalesDemand(
            {(day, STORE.id, PRODUCT.id): units for day, units in demand.items()}
        ),
    )


def run(scenario_: Scenario, orders: Mapping[date, int]) -> Metrics:
    collector = MetricsCollector()
    Simulator(scenario_, FixedOrdersPolicy(orders), DirectRouter(), observers=(collector,)).run()
    return collector.metrics


SECOND_STORE = Store(id=2, name="Second pharmacy", capacity_units=100)
TWO_STORE_DISTANCES = DistanceMatrix(
    {(0, 1): 50, (1, 0): 50, (0, 2): 60, (2, 0): 60, (1, 2): 15, (2, 1): 15}
)


class BothStoresPolicy:
    """Orders five units for each store on the first day, the second store being more urgent."""

    def plan(self, view: NetworkView) -> list[StoreOrder]:
        if view.day != FIRST_DAY:
            return []
        return [
            StoreOrder(SECOND_STORE.id, (OrderLine(PRODUCT.id, 5),)),
            StoreOrder(STORE.id, (OrderLine(PRODUCT.id, 5),)),
        ]


def two_store_scenario() -> Scenario:
    return Scenario(
        first_day=FIRST_DAY,
        last_day=FIRST_DAY,
        products=(PRODUCT,),
        stores=(STORE, SECOND_STORE),
        distances=TWO_STORE_DISTANCES,
        truck_capacity_units=1200,
        opening_depot_stock=(LotQuantity(FRESH_LOT, 10),),
        opening_store_stock={},
        supplier_receipts={},
        promotions=(),
        demand=RecordedSalesDemand({}),
    )


class FleetLimitTest(unittest.TestCase):
    def run_with(self, router, max_trucks: int | None) -> Metrics:
        collector = MetricsCollector()
        Simulator(
            two_store_scenario(),
            BothStoresPolicy(),
            router,
            max_trucks=max_trucks,
            observers=(collector,),
        ).run()
        return collector.metrics

    def test_unlimited_fleet_serves_every_order(self) -> None:
        metrics = self.run_with(DirectRouter(), max_trucks=None)
        self.assertEqual(metrics.trips, 2)
        self.assertEqual(metrics.units_delivered, 10)

    def test_small_fleet_serves_the_most_urgent_order_and_keeps_the_rest_in_the_depot(self) -> None:
        metrics = self.run_with(DirectRouter(), max_trucks=1)
        self.assertEqual(metrics.trips, 1)
        self.assertEqual(metrics.km_driven, 120)
        self.assertEqual(metrics.units_delivered, 5)
        self.assertEqual(metrics.most_trucks_in_a_day, 1)

    def test_one_truck_serves_both_stores_when_it_can_chain_them(self) -> None:
        metrics = self.run_with(ExactRouter(), max_trucks=1)
        self.assertEqual(metrics.trips, 1)
        self.assertEqual(metrics.km_driven, 50 + 15 + 60)
        self.assertEqual(metrics.units_delivered, 10)

    def test_failed_retry_does_not_rerun_routing_on_kept_orders(self) -> None:
        from lumen.routing.comparison import RouterWithReference

        wrapped = RouterWithReference(DirectRouter(), ExactRouter())
        Simulator(
            two_store_scenario(),
            BothStoresPolicy(),
            wrapped,
            max_trucks=1,
        ).run()
        # Only the one accepted single-store plan should have reached the reference router.
        self.assertEqual(wrapped.gap.days_compared, 1)

    def test_duplicate_or_unknown_product_lines_are_rejected(self) -> None:
        class DuplicateProductPolicy:
            def plan(self, view: NetworkView) -> list[StoreOrder]:
                return [StoreOrder(STORE.id, (OrderLine(PRODUCT.id, 2), OrderLine(PRODUCT.id, 3)))]

        class UnknownProductPolicy:
            def plan(self, view: NetworkView) -> list[StoreOrder]:
                return [StoreOrder(STORE.id, (OrderLine(999, 2),))]

        for bad_policy in (DuplicateProductPolicy(), UnknownProductPolicy()):
            with self.assertRaises(ValueError):
                Simulator(
                    scenario(depot=(LotQuantity(FRESH_LOT, 10),), store=(), demand={}),
                    bad_policy,
                    DirectRouter(),
                ).run()


class SimulatorTest(unittest.TestCase):
    def test_same_day_delivery_is_sold_and_shortfall_counts_as_lost_sales(self) -> None:
        metrics = run(
            scenario(
                depot=(LotQuantity(FRESH_LOT, 10),),
                store=(),
                demand={FIRST_DAY: 4, SECOND_DAY: 9},
            ),
            orders={FIRST_DAY: 10},
        )
        self.assertEqual(metrics.units_delivered, 10)
        self.assertEqual(metrics.units_sold, 10)
        self.assertEqual(metrics.lost_sales_units, 3)

    def test_out_of_stock_episode_is_a_day_closing_with_an_empty_shelf(self) -> None:
        metrics = run(
            scenario(depot=(), store=(LotQuantity(FRESH_LOT, 5),), demand={SECOND_DAY: 5}),
            orders={},
        )
        self.assertEqual(metrics.out_of_stock_episodes, 2)

    def test_each_delivery_is_one_round_trip(self) -> None:
        metrics = run(
            scenario(depot=(LotQuantity(FRESH_LOT, 10),), store=(), demand={}),
            orders={FIRST_DAY: 3, THIRD_DAY: 3},
        )
        self.assertEqual(metrics.trips, 2)
        self.assertEqual(metrics.km_driven, 200)

    def test_no_truck_leaves_when_the_depot_has_nothing_to_send(self) -> None:
        metrics = run(scenario(depot=(), store=(), demand={}), orders={FIRST_DAY: 3})
        self.assertEqual(metrics.trips, 0)
        self.assertEqual(metrics.km_driven, 0)

    def test_expired_units_are_split_between_depot_and_stores(self) -> None:
        metrics = run(
            scenario(
                depot=(LotQuantity(EXPIRING_LOT, 7),),
                store=(LotQuantity(EXPIRING_LOT, 2),),
                demand={},
            ),
            orders={},
        )
        self.assertEqual(metrics.expired_units_depot, 7)
        self.assertEqual(metrics.expired_units_stores, 2)

    def test_lot_shipped_on_its_expiry_day_is_scrapped_in_the_store_next_morning(self) -> None:
        metrics = run(
            scenario(depot=(LotQuantity(EXPIRING_LOT, 7),), store=(), demand={}),
            orders={FIRST_DAY: 7},
        )
        self.assertEqual(metrics.expired_units_depot, 0)
        self.assertEqual(metrics.expired_units_stores, 7)

    def test_route_longer_than_the_limit_is_rejected(self) -> None:
        simulator = Simulator(
            scenario(depot=(LotQuantity(FRESH_LOT, 10),), store=(), demand={}),
            FixedOrdersPolicy({FIRST_DAY: 3}),
            DirectRouter(),
            max_route_km=99,
        )
        with self.assertRaises(ValueError):
            simulator.run()

    def test_router_that_drops_a_load_is_rejected(self) -> None:
        simulator = Simulator(
            scenario(depot=(LotQuantity(FRESH_LOT, 10),), store=(), demand={}),
            FixedOrdersPolicy({FIRST_DAY: 3}),
            ForgetfulRouter(),
        )
        with self.assertRaises(ValueError):
            simulator.run()


if __name__ == "__main__":
    unittest.main()
