"""Depot allocation by need: earliest expiry leaves first and goes where it sells in time."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field

from lumen.domain import Delivery, DeliveryLine, LotQuantity, ProductId, StoreId, StoreOrder
from lumen.forecast import DemandModel
from lumen.inventory import LotStock
from lumen.picking import first_expired_first_out
from lumen.shelf_life import SellThroughRule
from lumen.view import NetworkView


@dataclass
class _Request:
    """One store asking for one product, and what it has been given so far."""

    store_id: StoreId
    requested: int
    shelf_units: int
    # Expected sales today, promotion included: decides who is short and who sells fastest.
    daily_rate: float
    # Sales on a day without promotion: what a lot can count on over its whole remaining life.
    ordinary_rate: float
    granted: int = 0
    picked: list[LotQuantity] = field(default_factory=list)

    @property
    def days_of_cover(self) -> float:
        if self.daily_rate == 0:
            return math.inf
        return self.shelf_units / self.daily_rate

    @property
    def units_picked(self) -> int:
        return sum(pick.units for pick in self.picked)


class NeedBasedAllocator:
    def __init__(self, estimator: DemandModel, sell_through: SellThroughRule) -> None:
        self._estimator = estimator
        self._sell_through = sell_through

    def allocate(
        self, depot: LotStock, orders: Sequence[StoreOrder], view: NetworkView
    ) -> list[Delivery]:
        requests = self._requests_by_product(orders, view)
        for product_id, product_requests in requests.items():
            _ration(product_requests, depot.on_hand(product_id))
            self._assign_lots(depot, product_id, product_requests, view)
        return [_delivery_for(order, requests) for order in orders]

    def _requests_by_product(
        self, orders: Sequence[StoreOrder], view: NetworkView
    ) -> dict[ProductId, list[_Request]]:
        requests: dict[ProductId, list[_Request]] = defaultdict(list)
        for order in orders:
            for line in order.lines:
                requests[line.product_id].append(
                    _Request(
                        store_id=order.store_id,
                        requested=line.units,
                        shelf_units=view.store_units(order.store_id, line.product_id),
                        daily_rate=self._estimator.daily_rate(
                            order.store_id, line.product_id, view.day
                        ),
                        ordinary_rate=self._estimator.ordinary_daily_rate(
                            order.store_id, line.product_id
                        ),
                    )
                )
        return requests

    def _assign_lots(
        self,
        depot: LotStock,
        product_id: ProductId,
        requests: Sequence[_Request],
        view: NetworkView,
    ) -> None:
        """Hand out lots, earliest expiry first, to the stores that sell this product fastest."""
        fastest_sellers_first = sorted(
            requests, key=lambda request: (-request.daily_rate, request.store_id)
        )
        lots = sorted(depot.lots(product_id), key=lambda held: first_expired_first_out(held.lot))
        for held in lots:
            lot_units_left = held.units
            for request in fastest_sellers_first:
                if lot_units_left == 0:
                    break
                shelf_limit = self._sell_through.shelf_limit(request.ordinary_rate, held.lot, view.day)
                room_on_shelf = shelf_limit - request.shelf_units - request.units_picked
                units = min(lot_units_left, request.granted - request.units_picked, room_on_shelf)
                if units <= 0:
                    continue
                depot.take_from_lot(held.lot, units)
                request.picked.append(LotQuantity(held.lot, units))
                lot_units_left -= units


def _ration(requests: Sequence[_Request], available: int) -> None:
    """Grant requests in full while stock lasts, starting with the fewest days of cover."""
    remaining = available
    for request in sorted(requests, key=lambda request: (request.days_of_cover, request.store_id)):
        request.granted = min(request.requested, remaining)
        remaining -= request.granted


def _delivery_for(order: StoreOrder, requests: dict[ProductId, list[_Request]]) -> Delivery:
    lines = []
    for line in order.lines:
        request = next(r for r in requests[line.product_id] if r.store_id == order.store_id)
        lines.append(DeliveryLine(line.product_id, line.units, tuple(request.picked)))
    return Delivery(order.store_id, tuple(lines))
