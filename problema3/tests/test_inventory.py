import unittest
from datetime import date

from lumen.domain import Lot, LotQuantity
from lumen.inventory import LotStock
from lumen.picking import first_expired_first_out, first_in_first_out

PRODUCT = 1
OLD_ENTRY_LATE_EXPIRY = Lot(id=1, product_id=PRODUCT, depot_entry=date(2025, 1, 1), expiry=date(2025, 12, 31))
NEW_ENTRY_EARLY_EXPIRY = Lot(id=2, product_id=PRODUCT, depot_entry=date(2025, 2, 1), expiry=date(2025, 6, 30))


def stock_with_both_lots() -> LotStock:
    stock = LotStock()
    stock.add(OLD_ENTRY_LATE_EXPIRY, 5)
    stock.add(NEW_ENTRY_EARLY_EXPIRY, 5)
    return stock


class LotStockTest(unittest.TestCase):
    def test_on_hand_sums_all_lots_of_the_product(self) -> None:
        self.assertEqual(stock_with_both_lots().on_hand(PRODUCT), 10)
        self.assertEqual(stock_with_both_lots().on_hand(999), 0)

    def test_fifo_empties_the_lot_that_entered_first(self) -> None:
        taken = stock_with_both_lots().take(PRODUCT, 7, first_in_first_out)
        self.assertEqual(
            taken, [LotQuantity(OLD_ENTRY_LATE_EXPIRY, 5), LotQuantity(NEW_ENTRY_EARLY_EXPIRY, 2)]
        )

    def test_fefo_empties_the_lot_that_expires_first(self) -> None:
        taken = stock_with_both_lots().take(PRODUCT, 7, first_expired_first_out)
        self.assertEqual(
            taken, [LotQuantity(NEW_ENTRY_EARLY_EXPIRY, 5), LotQuantity(OLD_ENTRY_LATE_EXPIRY, 2)]
        )

    def test_take_returns_only_what_is_available(self) -> None:
        stock = stock_with_both_lots()
        taken = stock.take(PRODUCT, 25, first_in_first_out)
        self.assertEqual(sum(pick.units for pick in taken), 10)
        self.assertEqual(stock.on_hand(PRODUCT), 0)

    def test_lot_is_kept_on_its_expiry_day_and_scrapped_the_day_after(self) -> None:
        stock = stock_with_both_lots()
        self.assertEqual(stock.remove_expired(NEW_ENTRY_EARLY_EXPIRY.expiry), [])
        scrapped = stock.remove_expired(date(2025, 7, 1))
        self.assertEqual(scrapped, [LotQuantity(NEW_ENTRY_EARLY_EXPIRY, 5)])
        self.assertEqual(stock.on_hand(PRODUCT), 5)


if __name__ == "__main__":
    unittest.main()
