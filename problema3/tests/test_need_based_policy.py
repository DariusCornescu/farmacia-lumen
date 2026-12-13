import unittest
from datetime import date, timedelta

from lumen.domain import DistanceMatrix, Lot, Product, Store, TruckLimits
from lumen.forecast import DemandEstimator
from lumen.inventory import LotStock
from lumen.policies.need_based import NeedBasedPolicy, NeedBasedSettings
from lumen.shelf_life import SellThroughRule
from lumen.view import NetworkView, SalesHistory

TODAY = date(2025, 3, 1)
PRODUCT = Product(id=1, name="Test syrup", shelf_life_days=730, units_per_case=12)
NEAR_STORE = Store(id=1, name="Near", capacity_units=1000)
FAR_STORE = Store(id=2, name="Far", capacity_units=1000)
FAR_NEIGHBOUR = Store(id=3, name="Next to far", capacity_units=1000)
STORES = (NEAR_STORE, FAR_STORE, FAR_NEIGHBOUR)
# The far store and its neighbour are 20 km apart and about 400 km from the depot.
DISTANCES = DistanceMatrix(
    {
        (0, 1): 10, (1, 0): 10,
        (0, 2): 400, (2, 0): 400,
        (0, 3): 410, (3, 0): 410,
        (1, 2): 395, (2, 1): 395,
        (1, 3): 405, (3, 1): 405,
        (2, 3): 20, (3, 2): 20,
    }
)
LONG_DATED = Lot(1, PRODUCT.id, date(2025, 1, 1), TODAY + timedelta(days=500))
RULE = SellThroughRule()
# These tests use a single product, so a store can expect at most one episode a day. The
# floor is lowered so that one empty shelf is enough to visit a store next to the depot.
SETTINGS = NeedBasedSettings(visit_risk_floor=0.5)


def policy_with_rates(rates: dict[int, int]) -> NeedBasedPolicy:
    estimator = DemandEstimator()
    for store_id, rate in rates.items():
        estimator.learn(store_id, PRODUCT.id, rate, shelf_was_empty=False)
    return NeedBasedPolicy(estimator, RULE, SETTINGS)


def view(
    shelf_units: dict[int, int],
    depot_units: int = 10_000,
    capacity: dict[int, int] | None = None,
    max_route_km: int | None = None,
) -> NetworkView:
    depot = LotStock()
    depot.add(LONG_DATED, depot_units)
    shelves = {store.id: LotStock() for store in STORES}
    for store_id, units in shelf_units.items():
        shelves[store_id].add(LONG_DATED, units)
    stores = tuple(
        Store(store.id, store.name, (capacity or {}).get(store.id, store.capacity_units))
        for store in STORES
    )
    return NetworkView(
        day=TODAY,
        # Day 0 makes the estimator skip learning from the view, so the rates set above stay.
        day_index=0,
        products=(PRODUCT,),
        stores=stores,
        distances=DISTANCES,
        truck=TruckLimits(1200, max_route_km),
        promotions=(),
        depot=depot,
        store_stock=shelves,
        sales=SalesHistory(),
    )


def ordered_units(orders) -> dict[int, int]:
    return {order.store_id: sum(line.units for line in order.lines) for order in orders}


class NeedBasedPolicyTest(unittest.TestCase):
    def test_store_with_plenty_of_stock_is_not_visited(self) -> None:
        orders = policy_with_rates({1: 5, 2: 5, 3: 5}).plan(view({1: 200, 2: 200, 3: 200}))
        self.assertEqual(orders, [])

    def test_empty_shelf_triggers_a_visit_for_a_nearby_store(self) -> None:
        orders = policy_with_rates({1: 5, 2: 5, 3: 5}).plan(view({1: 0, 2: 200, 3: 200}))
        self.assertEqual(list(ordered_units(orders)), [NEAR_STORE.id])

    def test_one_empty_shelf_is_not_worth_a_long_trip_on_its_own(self) -> None:
        orders = policy_with_rates({1: 5, 2: 5, 3: 5}).plan(view({1: 200, 2: 0, 3: 200}))
        self.assertEqual(orders, [])

    def test_far_store_gets_more_days_of_cover_than_a_near_one(self) -> None:
        strict = NeedBasedSettings(visit_risk_floor=0.5, visit_risk_per_100_km=0.0)
        estimator = DemandEstimator()
        for store in STORES:
            estimator.learn(store.id, PRODUCT.id, 10, shelf_was_empty=False)
        policy = NeedBasedPolicy(estimator, RULE, strict)

        units = ordered_units(policy.plan(view({})))

        self.assertGreater(units[FAR_STORE.id], units[NEAR_STORE.id])

    def test_neighbour_running_low_joins_a_truck_already_going_nearby(self) -> None:
        strict = NeedBasedSettings(visit_risk_floor=0.5, visit_risk_per_100_km=0.0)
        estimator = DemandEstimator()
        for store in STORES:
            estimator.learn(store.id, PRODUCT.id, 10, shelf_was_empty=False)
        policy = NeedBasedPolicy(estimator, RULE, strict)
        # The neighbour has 25 units at 10 per day: fine today, short within a few days.
        shelves = {NEAR_STORE.id: 500, FAR_STORE.id: 0, FAR_NEIGHBOUR.id: 25}

        visited = set(ordered_units(policy.plan(view(shelves))))

        self.assertEqual(visited, {FAR_STORE.id, FAR_NEIGHBOUR.id})

    def test_neighbour_stays_home_when_joining_is_switched_off(self) -> None:
        no_joining = NeedBasedSettings(
            visit_risk_floor=0.5, visit_risk_per_100_km=0.0, join_nearby_stores=False
        )
        estimator = DemandEstimator()
        for store in STORES:
            estimator.learn(store.id, PRODUCT.id, 10, shelf_was_empty=False)
        policy = NeedBasedPolicy(estimator, RULE, no_joining)
        shelves = {NEAR_STORE.id: 500, FAR_STORE.id: 0, FAR_NEIGHBOUR.id: 25}

        visited = set(ordered_units(policy.plan(view(shelves))))

        self.assertEqual(visited, {FAR_STORE.id})

    def test_most_urgent_store_is_listed_first(self) -> None:
        strict = NeedBasedSettings(visit_risk_floor=0.5, visit_risk_per_100_km=0.0)
        estimator = DemandEstimator()
        for store in STORES:
            estimator.learn(store.id, PRODUCT.id, 10, shelf_was_empty=False)
        policy = NeedBasedPolicy(estimator, RULE, strict)
        # Store 1 still has a few units, store 2 has none: store 2 is more urgent.
        orders = policy.plan(view({NEAR_STORE.id: 8, FAR_STORE.id: 0, FAR_NEIGHBOUR.id: 500}))

        self.assertEqual([order.store_id for order in orders], [FAR_STORE.id, NEAR_STORE.id])

    def test_neighbour_does_not_join_when_the_shared_route_would_be_too_long(self) -> None:
        strict = NeedBasedSettings(visit_risk_floor=0.5, visit_risk_per_100_km=0.0)
        estimator = DemandEstimator()
        for store in STORES:
            estimator.learn(store.id, PRODUCT.id, 10, shelf_was_empty=False)
        policy = NeedBasedPolicy(estimator, RULE, strict)
        shelves = {NEAR_STORE.id: 500, FAR_STORE.id: 0, FAR_NEIGHBOUR.id: 25}
        # Depot -> far -> neighbour -> depot is 830 km, over the 820 km limit.
        visited = set(ordered_units(policy.plan(view(shelves, max_route_km=820))))

        self.assertEqual(visited, {FAR_STORE.id})

    def test_neighbour_does_not_get_its_own_trip_when_nobody_goes_nearby(self) -> None:
        strict = NeedBasedSettings(visit_risk_floor=0.5, visit_risk_per_100_km=0.0)
        estimator = DemandEstimator()
        for store in STORES:
            estimator.learn(store.id, PRODUCT.id, 10, shelf_was_empty=False)
        policy = NeedBasedPolicy(estimator, RULE, strict)
        shelves = {NEAR_STORE.id: 500, FAR_STORE.id: 500, FAR_NEIGHBOUR.id: 25}

        self.assertEqual(policy.plan(view(shelves)), [])

    def test_order_is_scaled_down_to_fit_the_store(self) -> None:
        orders = policy_with_rates({1: 50}).plan(view({}, capacity={NEAR_STORE.id: 30}))
        self.assertLessEqual(ordered_units(orders)[NEAR_STORE.id], 30)

    def test_nothing_is_ordered_when_the_depot_has_none(self) -> None:
        orders = policy_with_rates({1: 5}).plan(view({1: 0}, depot_units=0))
        self.assertEqual(orders, [])

    def test_presence_units_acts_as_a_floor_not_an_extra_unit_on_fast_sellers(self) -> None:
        policy_with = NeedBasedPolicy(DemandEstimator(), SellThroughRule(presence_units=1), SETTINGS)
        policy_without = NeedBasedPolicy(DemandEstimator(), SellThroughRule(presence_units=0), SETTINGS)
        self.assertEqual(policy_with._target_units(10.0), policy_without._target_units(10.0))
        self.assertEqual(policy_with._target_units(0.0), 1)

    def test_scaling_to_capacity_preserves_urgent_empty_shelf_unit(self) -> None:
        from lumen.policies.need_based import _ProductNeed, _fit_into

        needs = [
            _ProductNeed(product_id=1, shelf_units=10, wanted_units=100, demand_today=5.0, demand_soon=25.0),
            _ProductNeed(product_id=2, shelf_units=0, wanted_units=1, demand_today=1.0, demand_soon=5.0),
        ]
        fitted = {need.product_id: need.wanted_units for need in _fit_into(needs, free_space=50)}
        self.assertEqual(fitted.get(2), 1)
        self.assertEqual(sum(fitted.values()), 50)


if __name__ == "__main__":
    unittest.main()
