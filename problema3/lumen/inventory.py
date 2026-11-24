"""Lot-level stock held at a single location (the depot or one store)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

from lumen.domain import Lot, LotId, LotOrder, LotQuantity, ProductId


class LotStock:
    def __init__(self) -> None:
        self._units: dict[ProductId, dict[LotId, int]] = {}
        self._lots: dict[LotId, Lot] = {}

    def add(self, lot: Lot, units: int) -> None:
        if units < 0:
            raise ValueError(f"cannot add {units} units of lot {lot.id}")
        if units == 0:
            return
        by_lot = self._units.setdefault(lot.product_id, {})
        by_lot[lot.id] = by_lot.get(lot.id, 0) + units
        self._lots[lot.id] = lot

    def on_hand(self, product_id: ProductId) -> int:
        return sum(self._units.get(product_id, {}).values())

    def lots(self, product_id: ProductId) -> tuple[LotQuantity, ...]:
        by_lot = self._units.get(product_id, {})
        return tuple(LotQuantity(self._lots[lot_id], units) for lot_id, units in by_lot.items())

    def all_lots(self) -> Iterator[LotQuantity]:
        for product_id in self._units:
            yield from self.lots(product_id)

    def take(self, product_id: ProductId, units: int, order: LotOrder) -> list[LotQuantity]:
        """Remove up to `units`, emptying lots in `order`. Returns what was actually taken."""
        if units < 0:
            raise ValueError(f"cannot take {units} units of product {product_id}")
        taken: list[LotQuantity] = []
        remaining = units
        for held in sorted(self.lots(product_id), key=lambda held: order(held.lot)):
            if remaining == 0:
                break
            picked = min(remaining, held.units)
            self._remove(held.lot, picked)
            taken.append(LotQuantity(held.lot, picked))
            remaining -= picked
        return taken

    def take_from_lot(self, lot: Lot, units: int) -> None:
        """Remove exactly `units` of one lot. Fails if the lot does not hold that many."""
        held = self._units.get(lot.product_id, {}).get(lot.id, 0)
        if not 0 < units <= held:
            raise ValueError(f"cannot take {units} units of lot {lot.id}: {held} on hand")
        self._remove(lot, units)

    def snapshot(self) -> LotStock:
        """An independent copy of the current stock."""
        copy = LotStock()
        copy._units = {product_id: dict(by_lot) for product_id, by_lot in self._units.items()}
        copy._lots = dict(self._lots)
        return copy

    def restore(self, snapshot: LotStock) -> None:
        """Go back to the stock held by `snapshot`."""
        self._units = {product_id: dict(by_lot) for product_id, by_lot in snapshot._units.items()}
        self._lots = dict(snapshot._lots)

    def remove_expired(self, day: date) -> list[LotQuantity]:
        expired = [held for held in self.all_lots() if held.lot.is_expired_on(day)]
        for held in expired:
            self._remove(held.lot, held.units)
        return expired

    def _remove(self, lot: Lot, units: int) -> None:
        by_lot = self._units[lot.product_id]
        by_lot[lot.id] -= units
        if by_lot[lot.id] > 0:
            return
        del by_lot[lot.id]
        del self._lots[lot.id]
