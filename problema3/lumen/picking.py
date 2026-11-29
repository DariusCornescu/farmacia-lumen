"""How the depot turns store orders into shipped lots."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol

from lumen.domain import Delivery, DeliveryLine, Lot, LotId, LotOrder, StoreOrder
from lumen.inventory import LotStock
from lumen.view import NetworkView


class Allocator(Protocol):
    def allocate(
        self, depot: LotStock, orders: Sequence[StoreOrder], view: NetworkView
    ) -> list[Delivery]:
        """Take lots out of `depot` to serve `orders` and return one delivery per order.

        The allocator decides which lots go to which store and who is served first when the
        depot cannot cover everything.
        """
        ...


class LotOrderAllocator:
    """Serves orders one after another, always emptying lots in the same fixed order."""

    def __init__(self, lot_order: LotOrder) -> None:
        self._lot_order = lot_order

    def allocate(
        self, depot: LotStock, orders: Sequence[StoreOrder], view: NetworkView
    ) -> list[Delivery]:
        return fulfil_orders(depot, orders, self._lot_order)


def first_in_first_out(lot: Lot) -> tuple[date, LotId]:
    """The lot that entered the depot first leaves first (baseline depot rule)."""
    return (lot.depot_entry, lot.id)


def first_expired_first_out(lot: Lot) -> tuple[date, LotId]:
    """The lot closest to its expiry date leaves first (how stores sell from the shelf)."""
    return (lot.expiry, lot.id)


def fulfil_orders(
    depot: LotStock, orders: Sequence[StoreOrder], lot_order: LotOrder
) -> list[Delivery]:
    """Ship each order from depot stock, in list order, sending as much as the depot has."""
    return [_fulfil_order(depot, order, lot_order) for order in orders]


def _fulfil_order(depot: LotStock, order: StoreOrder, lot_order: LotOrder) -> Delivery:
    lines = tuple(
        DeliveryLine(
            product_id=line.product_id,
            requested=line.units,
            picked=tuple(depot.take(line.product_id, line.units, lot_order)),
        )
        for line in order.lines
    )
    return Delivery(order.store_id, lines)
