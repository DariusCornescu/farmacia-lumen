"""The restocking formula that generated the logged data (see ENUNT.md)."""

from __future__ import annotations

from lumen.domain import OrderLine, StoreId, StoreOrder
from lumen.view import NetworkView

DELIVERY_CYCLE_DAYS = 3
HISTORY_WINDOW_DAYS = 7
REORDER_COVER_DAYS = 3
TARGET_COVER_DAYS = 6


def is_delivery_day(day_index: int, store_id: StoreId) -> bool:
    return (day_index + store_id) % DELIVERY_CYCLE_DAYS == 0


def order_quantity(stock: int, units_sold: int, history_days: int) -> int:
    """Units to order given the stock and the units sold over the last `history_days` days.

    Equivalent to `ceil(mean * 6 - stock)` when `stock < mean * 3`, with `mean = units_sold /
    history_days`. Written in integers so the result does not depend on float rounding.
    """
    if history_days == 0:
        return 0
    if stock * history_days >= REORDER_COVER_DAYS * units_sold:
        return 0
    shortfall = TARGET_COVER_DAYS * units_sold - stock * history_days
    return -(-shortfall // history_days)


class BaselinePolicy:
    def plan(self, view: NetworkView) -> list[StoreOrder]:
        orders: list[StoreOrder] = []
        for store in view.stores:
            if not is_delivery_day(view.day_index, store.id):
                continue
            lines = self._order_lines(view, store.id)
            if lines:
                orders.append(StoreOrder(store.id, lines))
        return orders

    def _order_lines(self, view: NetworkView, store_id: StoreId) -> tuple[OrderLine, ...]:
        # During the first week there are fewer than seven days of history to average over.
        history_days = min(view.day_index, HISTORY_WINDOW_DAYS)
        lines: list[OrderLine] = []
        for product in view.products:
            units = order_quantity(
                stock=view.store_units(store_id, product.id),
                units_sold=view.units_sold_in_last(HISTORY_WINDOW_DAYS, store_id, product.id),
                history_days=history_days,
            )
            if units > 0:
                lines.append(OrderLine(product.id, units))
        return tuple(lines)
