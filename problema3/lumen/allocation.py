"""Depot allocation by need: earliest expiry leaves first and goes where it sells in time."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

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
    shelf_lots: tuple[LotQuantity, ...]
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

    def competing_shelf_units(self, expiry: date) -> int:
        """Existing shelf stock that sells before or with a lot of this expiry under FEFO."""
        return sum(held.units for held in self.shelf_lots if held.lot.expiry <= expiry)


class NeedBasedAllocator:
    def __init__(self, estimator: DemandModel, sell_through: SellThroughRule) -> None:
        self._estimator = estimator
        self._sell_through = sell_through

    def allocate(
        self, depot: LotStock, orders: Sequence[StoreOrder], view: NetworkView
    ) -> list[Delivery]:
        # Keep the allocator composable with any policy, not just NeedBasedPolicy.
        self._estimator.learn_from_yesterday(view)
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
                        shelf_lots=view.store_lots(order.store_id, line.product_id),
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
        """Hand out lots, earliest expiry first, to the stores that sell this product fastest.

        If a short-dated lot has units left after respecting shortage grants (because a granted
        slow store cannot sell them before expiry), faster stores may absorb the unassignable
        remainder up to their original request without taking longer-dated stock from slow stores.
        """
        fastest_sellers_first = sorted(
            requests, key=lambda request: (-request.daily_rate, request.store_id)
        )
        lots = sorted(depot.lots(product_id), key=lambda held: first_expired_first_out(held.lot))
        for index, held in enumerate(lots):
            lot_units_left = held.units
            for request in fastest_sellers_first:
                if lot_units_left == 0:
                    break
                lot_units_left -= self._take_for(
                    depot, held, request, view.day, cap=request.granted, lot_units_left=lot_units_left
                )
            if lot_units_left == 0:
                continue
            later_units = sum(later.units for later in lots[index + 1 :])
            unmet_grants = sum(max(0, r.granted - r.units_picked) for r in requests)
            # Only units of this lot that cannot satisfy other stores' remaining grants are
            # unabsorbable by them; let faster sellers take those up to their full request.
            unabsorbable = min(lot_units_left, max(0, lot_units_left - max(0, unmet_grants - later_units)))
            if unabsorbable <= 0:
                # Even when later_units < unmet_grants, units nobody with remaining grant can absorb
                # would otherwise sit idle at the depot.
                grant_room = sum(
                    max(
                        0,
                        min(
                            r.granted - r.units_picked,
                            self._room_for_lot(r, held, view.day),
                        ),
                    )
                    for r in requests
                )
                unabsorbable = max(0, lot_units_left - grant_room)
            for request in fastest_sellers_first:
                if unabsorbable == 0:
                    break
                taken = self._take_for(
                    depot, held, request, view.day, cap=request.requested, lot_units_left=unabsorbable
                )
                unabsorbable -= taken

    def _room_for_lot(self, request: _Request, held: LotQuantity, day: date) -> int:
        shelf_limit = self._sell_through.shelf_limit(request.ordinary_rate, held.lot, day)
        return shelf_limit - request.competing_shelf_units(held.lot.expiry) - request.units_picked

    def _take_for(
        self,
        depot: LotStock,
        held: LotQuantity,
        request: _Request,
        day: date,
        cap: int,
        lot_units_left: int,
    ) -> int:
        room_on_shelf = self._room_for_lot(request, held, day)
        units = min(lot_units_left, cap - request.units_picked, room_on_shelf)
        if units <= 0:
            return 0
        depot.take_from_lot(held.lot, units)
        for index, existing in enumerate(request.picked):
            if existing.lot.id == held.lot.id:
                request.picked[index] = LotQuantity(held.lot, existing.units + units)
                return units
        request.picked.append(LotQuantity(held.lot, units))
        return units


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
