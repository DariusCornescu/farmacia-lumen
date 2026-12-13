import unittest
from datetime import date, timedelta

from lumen.domain import DistanceMatrix, Product, Promotion, Store, TruckLimits
from lumen.forecast import DemandEstimator, MovingAverageEstimator, chance_of_selling_out
from lumen.inventory import LotStock
from lumen.view import NetworkView, SalesHistory

STORE, PRODUCT = 1, 1


def estimator_after(observations: list[tuple[int, bool]], evaporation: float = 0.5) -> DemandEstimator:
    estimator = DemandEstimator(evaporation)
    for sold, shelf_was_empty in observations:
        estimator.learn(STORE, PRODUCT, sold, shelf_was_empty)
    return estimator


class DemandEstimatorTest(unittest.TestCase):
    def test_rate_is_zero_before_any_sale_is_seen(self) -> None:
        self.assertEqual(DemandEstimator().ordinary_daily_rate(STORE, PRODUCT), 0.0)

    def test_first_day_sets_the_rate_without_start_up_bias(self) -> None:
        self.assertAlmostEqual(estimator_after([(8, False)]).ordinary_daily_rate(STORE, PRODUCT), 8.0)

    def test_new_days_reinforce_and_old_days_evaporate(self) -> None:
        estimator = estimator_after([(8, False), (0, False)])
        # weights 0.25 for the old day and 0.5 for the new one: (0.25 * 8 + 0.5 * 0) / 0.75
        self.assertAlmostEqual(estimator.ordinary_daily_rate(STORE, PRODUCT), 8 / 3)

    def test_empty_shelf_day_does_not_pull_the_rate_down(self) -> None:
        estimator = estimator_after([(8, False), (0, True), (0, True), (0, True)])
        self.assertAlmostEqual(estimator.ordinary_daily_rate(STORE, PRODUCT), 8.0)

    def test_empty_shelf_day_that_sold_more_than_expected_still_counts(self) -> None:
        estimator = estimator_after([(2, False), (10, True)])
        self.assertGreater(estimator.ordinary_daily_rate(STORE, PRODUCT), 2.0)

    def test_stocked_shelf_with_no_sales_is_real_zero_demand(self) -> None:
        estimator = estimator_after([(8, False)] + [(0, False)] * 20)
        self.assertLess(estimator.ordinary_daily_rate(STORE, PRODUCT), 0.01)

    def test_empty_shelf_days_count_as_zero_demand_when_the_rule_is_off(self) -> None:
        estimator = DemandEstimator(evaporation=0.5, skip_empty_shelf_days=False)
        estimator.learn(STORE, PRODUCT, 8, shelf_was_empty=False)
        for _ in range(3):
            estimator.learn(STORE, PRODUCT, 0, shelf_was_empty=True)
        self.assertLess(estimator.ordinary_daily_rate(STORE, PRODUCT), 1.0)

    def test_rejects_evaporation_outside_zero_one(self) -> None:
        with self.assertRaises(ValueError):
            DemandEstimator(evaporation=0.0)


class MovingAverageEstimatorTest(unittest.TestCase):
    def view_after(self, sales_by_days_ago: dict[int, int], day_index: int) -> NetworkView:
        today = date(2025, 3, 10)
        history = SalesHistory()
        for days_ago, units in sales_by_days_ago.items():
            history.record(today - timedelta(days=days_ago), STORE, PRODUCT, units)
        return NetworkView(
            day=today,
            day_index=day_index,
            products=(Product(PRODUCT, "Test syrup", 730, 12),),
            stores=(Store(STORE, "Test pharmacy", 500),),
            distances=DistanceMatrix({}),
            truck=TruckLimits(1200),
            promotions=(),
            depot=LotStock(),
            store_stock={STORE: LotStock()},
            sales=history,
        )

    def test_averages_the_last_seven_days_like_the_baseline(self) -> None:
        estimator = MovingAverageEstimator()
        estimator.learn_from_yesterday(self.view_after({1: 7, 3: 7, 9: 100}, day_index=30))
        self.assertAlmostEqual(estimator.ordinary_daily_rate(STORE, PRODUCT), 2.0)
        self.assertAlmostEqual(estimator.expected_demand(STORE, PRODUCT, date(2025, 3, 10), 3), 6.0)

    def test_first_week_divides_by_the_days_of_history(self) -> None:
        estimator = MovingAverageEstimator()
        estimator.learn_from_yesterday(self.view_after({1: 6, 2: 6}, day_index=2))
        self.assertAlmostEqual(estimator.ordinary_daily_rate(STORE, PRODUCT), 6.0)


PROMOTION = Promotion(
    id=1,
    name="Two plus one",
    kind="2+1",
    value=0.0,
    start=date(2025, 9, 8),
    end=date(2025, 9, 14),
    product_ids=frozenset({PRODUCT}),
)
LATER_PROMOTION = Promotion(
    id=2,
    name="Two plus one again",
    kind="2+1",
    value=0.0,
    start=date(2025, 11, 3),
    end=date(2025, 11, 9),
    product_ids=frozenset({PRODUCT}),
)
BEFORE, DURING, AFTER = date(2025, 9, 1), date(2025, 9, 10), date(2025, 9, 20)


def estimator_with_steady_sales(units_per_day: int = 10) -> DemandEstimator:
    estimator = DemandEstimator(promotions=(PROMOTION, LATER_PROMOTION), prior_uplift=1.5)
    for _ in range(30):
        estimator.learn(STORE, PRODUCT, units_per_day, shelf_was_empty=False)
    return estimator


class PromotionUpliftTest(unittest.TestCase):
    def test_days_outside_a_promotion_use_the_ordinary_rate(self) -> None:
        estimator = estimator_with_steady_sales()
        self.assertAlmostEqual(estimator.daily_rate(STORE, PRODUCT, BEFORE), 10.0, places=3)
        self.assertAlmostEqual(estimator.daily_rate(STORE, PRODUCT, AFTER), 10.0, places=3)

    def test_unseen_promotion_starts_from_the_prior_uplift(self) -> None:
        estimator = estimator_with_steady_sales()
        self.assertAlmostEqual(estimator.daily_rate(STORE, PRODUCT, DURING), 15.0, places=3)

    def test_uplift_is_learned_from_the_sales_of_the_promotion(self) -> None:
        estimator = estimator_with_steady_sales()
        for _ in range(10):
            estimator.learn(STORE, PRODUCT, 36, shelf_was_empty=False, promotion=PROMOTION)
        self.assertAlmostEqual(estimator.daily_rate(STORE, PRODUCT, DURING), 36.0, delta=3.0)

    def test_ordinary_rate_is_not_inflated_by_promotion_sales(self) -> None:
        estimator = estimator_with_steady_sales()
        for _ in range(10):
            estimator.learn(STORE, PRODUCT, 36, shelf_was_empty=False, promotion=PROMOTION)
        self.assertLess(estimator.ordinary_daily_rate(STORE, PRODUCT), 20.0)
        self.assertLess(estimator.daily_rate(STORE, PRODUCT, AFTER), 20.0)

    def test_next_promotion_of_the_same_kind_starts_from_what_was_learned(self) -> None:
        estimator = estimator_with_steady_sales()
        for _ in range(10):
            estimator.learn(STORE, PRODUCT, 36, shelf_was_empty=False, promotion=PROMOTION)
        ordinary = estimator.ordinary_daily_rate(STORE, PRODUCT)
        next_promotion_rate = estimator.daily_rate(STORE, PRODUCT, LATER_PROMOTION.start)
        self.assertGreater(next_promotion_rate / ordinary, 2.0)

    def test_expected_demand_adds_up_days_inside_and_outside_the_promotion(self) -> None:
        estimator = estimator_with_steady_sales()
        # Two ordinary days (Sep 6-7) and two promotion days (Sep 8-9) at the prior uplift.
        demand = estimator.expected_demand(STORE, PRODUCT, date(2025, 9, 6), days=4)
        self.assertAlmostEqual(demand, 10 + 10 + 15 + 15, places=2)

    def test_expected_demand_counts_a_partial_last_day(self) -> None:
        estimator = estimator_with_steady_sales()
        self.assertAlmostEqual(
            estimator.expected_demand(STORE, PRODUCT, BEFORE, days=2.5), 25.0, places=2
        )

    def test_promotion_learning_is_independent_of_store_order_within_a_day(self) -> None:
        day = PROMOTION.start
        next_day = day + timedelta(days=1)
        stores_asc = tuple(Store(i, f"S{i}", 500) for i in range(1, 6))
        stores_desc = tuple(reversed(stores_asc))
        product = Product(PRODUCT, "P", 365, 12)

        def run_for(stores: tuple[Store, ...]) -> dict[int, float]:
            est = DemandEstimator(promotions=(PROMOTION,), prior_uplift=1.5)
            for s in stores:
                for _ in range(10):
                    est.learn(s.id, PRODUCT, 10, shelf_was_empty=False)
            history = SalesHistory()
            for s in stores:
                history.record(day, s.id, PRODUCT, 36)
            net_view = NetworkView(
                day=next_day,
                day_index=11,
                products=(product,),
                stores=stores,
                distances=DistanceMatrix({}),
                truck=TruckLimits(1200),
                promotions=(PROMOTION,),
                depot=LotStock(),
                store_stock={s.id: LotStock() for s in stores},
                sales=history,
            )
            est.learn_from_yesterday(net_view)
            return {s.id: est.ordinary_daily_rate(s.id, PRODUCT) for s in stores}

        asc_rates = run_for(stores_asc)
        desc_rates = run_for(stores_desc)
        self.assertEqual(len({round(v, 9) for v in asc_rates.values()}), 1)
        for store_id in asc_rates:
            self.assertAlmostEqual(asc_rates[store_id], desc_rates[store_id], places=9)


class ChanceOfSellingOutTest(unittest.TestCase):
    def test_empty_shelf_is_certain_to_close_empty(self) -> None:
        self.assertEqual(chance_of_selling_out(expected_demand=0.0, shelf_units=0), 1.0)

    def test_no_demand_never_empties_a_stocked_shelf(self) -> None:
        self.assertEqual(chance_of_selling_out(expected_demand=0.0, shelf_units=3), 0.0)

    def test_matches_the_poisson_tail(self) -> None:
        # P(Poisson(2) >= 1) = 1 - e^-2 ; P(Poisson(2) >= 3) = 1 - 5 e^-2
        self.assertAlmostEqual(chance_of_selling_out(2.0, 1), 0.8646647, places=6)
        self.assertAlmostEqual(chance_of_selling_out(2.0, 3), 0.3233236, places=6)

    def test_more_stock_means_less_risk(self) -> None:
        self.assertGreater(chance_of_selling_out(3.0, 2), chance_of_selling_out(3.0, 6))

    def test_large_expected_demand_does_not_underflow_to_one(self) -> None:
        self.assertLess(chance_of_selling_out(800.0, 10_000), 1e-9)
        self.assertGreater(chance_of_selling_out(800.0, 700), 0.99)


if __name__ == "__main__":
    unittest.main()
