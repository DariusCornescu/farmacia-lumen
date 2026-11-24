import unittest

from lumen.policies.baseline import is_delivery_day, order_quantity


class OrderQuantityTest(unittest.TestCase):
    def test_orders_up_to_six_days_of_cover_when_below_three(self) -> None:
        # mean = 14 / 7 = 2 per day, threshold 6, target 12
        self.assertEqual(order_quantity(stock=5, units_sold=14, history_days=7), 7)

    def test_orders_nothing_at_or_above_three_days_of_cover(self) -> None:
        self.assertEqual(order_quantity(stock=6, units_sold=14, history_days=7), 0)

    def test_rounds_a_fractional_shortfall_up(self) -> None:
        # mean = 12 / 7, target 10.29, stock 2 -> ceil(8.29) = 9 (row logged on 2025-07-11)
        self.assertEqual(order_quantity(stock=2, units_sold=12, history_days=7), 9)

    def test_first_week_divides_by_the_days_of_history_available(self) -> None:
        # one day of history with 8 sold: mean 8, target 48 (row logged on 2025-07-05)
        self.assertEqual(order_quantity(stock=5, units_sold=8, history_days=1), 43)

    def test_orders_nothing_without_history(self) -> None:
        self.assertEqual(order_quantity(stock=0, units_sold=0, history_days=0), 0)

    def test_empty_shelf_with_no_recent_sales_is_never_reordered(self) -> None:
        # Known weakness of the baseline: a stock-out that lasts a week becomes permanent.
        self.assertEqual(order_quantity(stock=0, units_sold=0, history_days=7), 0)


class DeliveryScheduleTest(unittest.TestCase):
    def test_each_store_is_served_every_third_day(self) -> None:
        served_days = [day for day in range(9) if is_delivery_day(day, store_id=2)]
        self.assertEqual(served_days, [1, 4, 7])

    def test_day_zero_serves_store_ids_divisible_by_three(self) -> None:
        served_stores = [store for store in range(1, 20) if is_delivery_day(0, store)]
        self.assertEqual(served_stores, [3, 6, 9, 12, 15, 18])


if __name__ == "__main__":
    unittest.main()
