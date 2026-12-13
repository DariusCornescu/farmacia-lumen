import unittest
from datetime import date, timedelta

from lumen.allocation import NeedBasedAllocator
from lumen.domain import DistanceMatrix, Lot, OrderLine, Product, Store, StoreOrder, TruckLimits
from lumen.forecast import DemandEstimator
from lumen.inventory import LotStock
from lumen.shelf_life import SellThroughRule
from lumen.view import NetworkView, SalesHistory

TODAY = date(2025, 3, 1)
PRODUCT = Product(id=1, name="Test syrup", shelf_life_days=180, units_per_case=6)
FAST_STORE = Store(id=1, name="Fast seller", capacity_units=500)
SLOW_STORE = Store(id=2, name="Slow seller", capacity_units=500)
RULE = SellThroughRule(safety_margin_days=3, presence_units=1, presence_min_days=120)


def lot(lot_id: int, days_left: int) -> Lot:
    return Lot(lot_id, PRODUCT.id, depot_entry=date(2025, 1, lot_id), expiry=TODAY + timedelta(days=days_left))


def estimator(fast_rate: int, slow_rate: int) -> DemandEstimator:
    rates = DemandEstimator()
    rates.learn(FAST_STORE.id, PRODUCT.id, fast_rate, shelf_was_empty=False)
    rates.learn(SLOW_STORE.id, PRODUCT.id, slow_rate, shelf_was_empty=False)
    return rates


def view(depot: LotStock, shelf_units: dict[int, int]) -> NetworkView:
    shelves = {FAST_STORE.id: LotStock(), SLOW_STORE.id: LotStock()}
    for store_id, units in shelf_units.items():
        shelves[store_id].add(lot(9, days_left=400), units)
    return NetworkView(
        day=TODAY,
        # Day 0 makes the estimator skip learning from the empty history, keeping pre-seeded rates.
        day_index=0,
        products=(PRODUCT,),
        stores=(FAST_STORE, SLOW_STORE),
        distances=DistanceMatrix({}),
        truck=TruckLimits(1200),
        promotions=(),
        depot=depot,
        store_stock=shelves,
        sales=SalesHistory(),
    )


def depot_with(*lots: tuple[Lot, int]) -> LotStock:
    depot = LotStock()
    for held_lot, units in lots:
        depot.add(held_lot, units)
    return depot


def order(store: Store, units: int) -> StoreOrder:
    return StoreOrder(store.id, (OrderLine(PRODUCT.id, units),))


def picked(deliveries, store: Store) -> dict[int, int]:
    delivery = next(d for d in deliveries if d.store_id == store.id)
    return {pick.lot.id: pick.units for line in delivery.lines for pick in line.picked}


class NeedBasedAllocatorTest(unittest.TestCase):
    def test_earliest_expiry_leaves_first_even_if_it_entered_the_depot_last(self) -> None:
        late_entry_early_expiry = Lot(2, PRODUCT.id, date(2025, 2, 1), TODAY + timedelta(days=60))
        early_entry_late_expiry = Lot(1, PRODUCT.id, date(2025, 1, 1), TODAY + timedelta(days=300))
        depot = depot_with((early_entry_late_expiry, 50), (late_entry_early_expiry, 50))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=1), RULE)

        deliveries = allocator.allocate(depot, [order(FAST_STORE, 20)], view(depot, {}))

        self.assertEqual(picked(deliveries, FAST_STORE), {2: 20})

    def test_lot_does_not_go_where_it_cannot_sell_before_expiry(self) -> None:
        # 10 days left, 3 kept as margin: the slow store can sell 8 units in time, not 30.
        depot = depot_with((lot(1, days_left=10), 100))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=1), RULE)

        deliveries = allocator.allocate(depot, [order(SLOW_STORE, 30)], view(depot, {}))

        self.assertEqual(picked(deliveries, SLOW_STORE), {1: 8})

    def test_lot_expiring_today_is_never_shipped(self) -> None:
        depot = depot_with((lot(1, days_left=0), 100))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=1), RULE)

        deliveries = allocator.allocate(depot, [order(FAST_STORE, 30)], view(depot, {}))

        self.assertEqual(picked(deliveries, FAST_STORE), {})
        self.assertEqual(depot.on_hand(PRODUCT.id), 100)

    def test_short_dated_lot_goes_to_the_fast_seller_and_long_dated_to_the_slow_one(self) -> None:
        depot = depot_with((lot(1, days_left=12), 40), (lot(2, days_left=300), 40))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=1), RULE)

        deliveries = allocator.allocate(
            depot, [order(SLOW_STORE, 20), order(FAST_STORE, 40)], view(depot, {})
        )

        self.assertEqual(picked(deliveries, FAST_STORE), {1: 40})
        self.assertEqual(picked(deliveries, SLOW_STORE), {2: 20})

    def test_shortage_serves_the_store_with_fewest_days_of_cover_not_the_lowest_id(self) -> None:
        depot = depot_with((lot(1, days_left=300), 15))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=5), RULE)
        # Store 1 holds 50 units at 10 per day (5 days). Store 2 holds 5 at 5 per day (1 day).
        shelves = {FAST_STORE.id: 50, SLOW_STORE.id: 5}

        deliveries = allocator.allocate(
            depot, [order(FAST_STORE, 15), order(SLOW_STORE, 15)], view(depot, shelves)
        )

        self.assertEqual(picked(deliveries, SLOW_STORE), {1: 15})
        self.assertEqual(picked(deliveries, FAST_STORE), {})

    def test_slowest_seller_still_gets_one_unit_of_a_long_dated_lot(self) -> None:
        depot = depot_with((lot(1, days_left=300), 10))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=0), RULE)

        deliveries = allocator.allocate(depot, [order(SLOW_STORE, 5)], view(depot, {}))

        self.assertEqual(picked(deliveries, SLOW_STORE), {1: 1})

    def test_long_dated_shelf_stock_does_not_block_shorter_dated_incoming_lot(self) -> None:
        # Shelf holds 50 units expiring in 400 days; incoming lot expires in 10 days (8 sellable).
        # Under FEFO the store sells the 10-day lot first, so it can still absorb 8 units.
        depot = depot_with((lot(1, days_left=10), 20))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=1), RULE)

        deliveries = allocator.allocate(depot, [order(SLOW_STORE, 10)], view(depot, {SLOW_STORE.id: 50}))

        self.assertEqual(picked(deliveries, SLOW_STORE), {1: 8})

    def test_allocator_learns_yesterday_when_used_without_need_based_policy(self) -> None:
        depot = depot_with((lot(1, days_left=20), 50))
        fresh_estimator = DemandEstimator()
        allocator = NeedBasedAllocator(fresh_estimator, RULE)
        history = SalesHistory()
        history.record(TODAY - timedelta(days=1), FAST_STORE.id, PRODUCT.id, 10)
        net_view = NetworkView(
            day=TODAY,
            day_index=1,
            products=(PRODUCT,),
            stores=(FAST_STORE, SLOW_STORE),
            distances=DistanceMatrix({}),
            truck=TruckLimits(1200),
            promotions=(),
            depot=depot,
            store_stock={FAST_STORE.id: LotStock(), SLOW_STORE.id: LotStock()},
            sales=history,
        )

        deliveries = allocator.allocate(depot, [order(FAST_STORE, 25)], net_view)

        self.assertEqual(picked(deliveries, FAST_STORE), {1: 25})

    def test_unabsorbable_short_dated_shortage_units_go_to_fast_seller(self) -> None:
        # Depot has 20 short-dated (10d) + 20 long-dated (300d) = 40 total.
        # Slow (rate 1, shelf 0) asks 30 -> granted 30, can only take 8 of short-dated.
        # Fast (rate 10, shelf 10) asks 30 -> granted 10, absorbs the leftover 2 short-dated too.
        depot = depot_with((lot(1, days_left=10), 20), (lot(2, days_left=300), 20))
        allocator = NeedBasedAllocator(estimator(fast_rate=10, slow_rate=1), RULE)

        deliveries = allocator.allocate(
            depot,
            [order(SLOW_STORE, 30), order(FAST_STORE, 30)],
            view(depot, {FAST_STORE.id: 10}),
        )

        self.assertEqual(picked(deliveries, FAST_STORE), {1: 12})
        self.assertEqual(picked(deliveries, SLOW_STORE), {1: 8, 2: 20})


if __name__ == "__main__":
    unittest.main()
