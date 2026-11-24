"""How much of a lot a store can hold without it expiring on the shelf."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from lumen.domain import Lot


@dataclass(frozen=True)
class SellThroughRule:
    """A lot only goes where the store is expected to sell it before it expires.

    `safety_margin_days` is how many selling days we refuse to count on. `presence_units` is the
    small stock we keep on the shelf of even the slowest seller, allowed only for lots that still
    have at least `presence_min_days` left, so the risk of scrapping them is far away.
    """

    safety_margin_days: int = 3
    presence_units: int = 1
    presence_min_days: int = 120

    def shelf_limit(self, daily_rate: float, lot: Lot, day: date) -> int:
        """Most units of this product the store may hold, counting this lot, as of `day`."""
        days_left = (lot.expiry - day).days
        sellable_days = days_left + 1 - self.safety_margin_days
        if sellable_days <= 0:
            return 0
        limit = math.floor(daily_rate * sellable_days)
        if days_left >= self.presence_min_days:
            return max(limit, self.presence_units)
        return limit
