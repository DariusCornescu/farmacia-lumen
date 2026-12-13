"""Daily demand estimate per store and product, learned from the sales seen so far."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Protocol

from lumen.domain import ProductId, Promotion, StoreId
from lumen.view import NetworkView

DEFAULT_EVAPORATION = 0.1
# Uplift assumed for a promotion nobody has seen yet, and how many units of ordinary demand
# that assumption is worth before the promotion's own sales take over.
DEFAULT_PRIOR_UPLIFT = 1.5
PRIOR_UPLIFT_WEIGHT_UNITS = 20.0


class PromotionCalendar:
    """Which promotion, if any, applies to a product on a given day."""

    def __init__(self, promotions: Sequence[Promotion] = ()) -> None:
        self._by_product: dict[ProductId, list[Promotion]] = defaultdict(list)
        for promotion in promotions:
            for product_id in promotion.product_ids:
                self._by_product[product_id].append(promotion)

    def active(self, product_id: ProductId, day: date) -> Promotion | None:
        for promotion in self._by_product.get(product_id, ()):
            if promotion.is_active_on(day):
                return promotion
        return None


class DemandModel(Protocol):
    """What the policy and the allocator need to know about demand."""

    def learn_from_yesterday(self, view: NetworkView) -> None:
        """Update the estimates with the sales of the day before `view.day`."""
        ...

    def ordinary_daily_rate(self, store_id: StoreId, product_id: ProductId) -> float:
        """Expected units sold on a day without a promotion."""
        ...

    def daily_rate(self, store_id: StoreId, product_id: ProductId, day: date) -> float:
        """Expected units sold on `day`."""
        ...

    def expected_demand(
        self, store_id: StoreId, product_id: ProductId, first_day: date, days: float
    ) -> float:
        """Expected units sold over `days` days starting on `first_day`."""
        ...


class MovingAverageEstimator:
    """The baseline's estimate: plain average of the last days, empty-shelf days included."""

    def __init__(self, window_days: int = 7) -> None:
        self._window_days = window_days
        self._rates: dict[tuple[StoreId, ProductId], float] = {}

    def learn_from_yesterday(self, view: NetworkView) -> None:
        history_days = min(view.day_index, self._window_days)
        if history_days == 0:
            return
        for store in view.stores:
            for product in view.products:
                sold = view.units_sold_in_last(self._window_days, store.id, product.id)
                self._rates[(store.id, product.id)] = sold / history_days

    def ordinary_daily_rate(self, store_id: StoreId, product_id: ProductId) -> float:
        return self._rates.get((store_id, product_id), 0.0)

    def daily_rate(self, store_id: StoreId, product_id: ProductId, day: date) -> float:
        return self.ordinary_daily_rate(store_id, product_id)

    def expected_demand(
        self, store_id: StoreId, product_id: ProductId, first_day: date, days: float
    ) -> float:
        return self.ordinary_daily_rate(store_id, product_id) * days


class DemandEstimator:
    """Exponential moving average of daily sales, with evaporation of old days.

    Each new day reinforces the estimate with weight `evaporation` and the weight of everything
    older shrinks by the same factor. A day that closed with an empty shelf is skipped, because
    its sales only show how much stock was there, not how much customers wanted. The exception is
    an empty-shelf day that still sold more than expected: demand was at least that high.

    Promotion dates are known in advance, their effect is not. The uplift of a promotion is
    learned from its own sales, pooled over all stores and products it covers. Before a promotion
    has sales of its own, the uplift comes from earlier promotions of the same kind, or from a
    fixed prior when there are none.
    """

    def __init__(
        self,
        evaporation: float = DEFAULT_EVAPORATION,
        promotions: Sequence[Promotion] = (),
        prior_uplift: float = DEFAULT_PRIOR_UPLIFT,
        skip_empty_shelf_days: bool = True,
    ) -> None:
        if not 0 < evaporation <= 1:
            raise ValueError(f"evaporation must be in (0, 1], got {evaporation}")
        self._evaporation = evaporation
        self._calendar = PromotionCalendar(promotions)
        self._promotion_kind = {promotion.id: promotion.kind for promotion in promotions}
        self._prior_uplift = prior_uplift
        self._skip_empty_shelf_days = skip_empty_shelf_days
        self._weighted_sales: dict[tuple[StoreId, ProductId], float] = {}
        self._weight: dict[tuple[StoreId, ProductId], float] = {}
        # Per promotion: units sold while it ran, and units the ordinary rate predicted.
        self._promotion_sold: dict[int, float] = defaultdict(float)
        self._promotion_expected: dict[int, float] = defaultdict(float)
        self._last_learned_day: date | None = None

    def learn_from_yesterday(self, view: NetworkView) -> None:
        """Fold yesterday's sales into the estimates. Safe to call more than once per day."""
        yesterday = view.day - timedelta(days=1)
        if view.day_index == 0 or self._last_learned_day == yesterday:
            return
        self._last_learned_day = yesterday
        # Snapshot promotion uplifts for the whole day so every store/product sees the same
        # prior regardless of iteration order, then apply the day's promotion totals together.
        uplifts: dict[int, float] = {}
        promo_sold: dict[int, float] = defaultdict(float)
        promo_expected: dict[int, float] = defaultdict(float)
        for store in view.stores:
            for product in view.products:
                promotion = self._calendar.active(product.id, yesterday)
                uplift = None
                if promotion is not None:
                    uplift = uplifts.setdefault(promotion.id, self._uplift(promotion))
                self._learn_observation(
                    store.id,
                    product.id,
                    sold=view.units_sold_on(yesterday, store.id, product.id),
                    shelf_was_empty=view.shelf_closed_empty_on(yesterday, store.id, product.id),
                    promotion=promotion,
                    uplift_override=uplift,
                    promo_sold_sink=promo_sold,
                    promo_expected_sink=promo_expected,
                )
        for promotion_id, sold in promo_sold.items():
            self._promotion_sold[promotion_id] += sold
        for promotion_id, expected in promo_expected.items():
            self._promotion_expected[promotion_id] += expected

    def learn(
        self,
        store_id: StoreId,
        product_id: ProductId,
        sold: int,
        shelf_was_empty: bool,
        promotion: Promotion | None = None,
    ) -> None:
        self._learn_observation(
            store_id,
            product_id,
            sold=sold,
            shelf_was_empty=shelf_was_empty,
            promotion=promotion,
            uplift_override=None,
            promo_sold_sink=self._promotion_sold,
            promo_expected_sink=self._promotion_expected,
        )

    def _learn_observation(
        self,
        store_id: StoreId,
        product_id: ProductId,
        sold: int,
        shelf_was_empty: bool,
        promotion: Promotion | None,
        uplift_override: float | None,
        promo_sold_sink: dict[int, float],
        promo_expected_sink: dict[int, float],
    ) -> None:
        ordinary_rate = self.ordinary_daily_rate(store_id, product_id)
        uplift = self._uplift(promotion) if uplift_override is None else uplift_override
        uninformative = shelf_was_empty and sold <= ordinary_rate * uplift
        if uninformative and self._skip_empty_shelf_days:
            return
        if promotion is not None:
            promo_sold_sink[promotion.id] += sold
            promo_expected_sink[promotion.id] += ordinary_rate
        # During a promotion the ordinary rate keeps learning from sales with the uplift removed,
        # so it still follows the season and is not stale when the promotion ends.
        ordinary_sales = sold / uplift
        key = (store_id, product_id)
        keep = 1 - self._evaporation
        self._weighted_sales[key] = (
            keep * self._weighted_sales.get(key, 0.0) + self._evaporation * ordinary_sales
        )
        self._weight[key] = keep * self._weight.get(key, 0.0) + self._evaporation

    def ordinary_daily_rate(self, store_id: StoreId, product_id: ProductId) -> float:
        """Expected units sold on a day without a promotion. Zero until a sale is seen."""
        weight = self._weight.get((store_id, product_id), 0.0)
        if weight == 0:
            return 0.0
        # Dividing by the accumulated weight removes the start-up bias toward zero.
        return self._weighted_sales[(store_id, product_id)] / weight

    def daily_rate(self, store_id: StoreId, product_id: ProductId, day: date) -> float:
        """Expected units sold on `day`, including the uplift of a promotion running then."""
        uplift = self._uplift(self._calendar.active(product_id, day))
        return self.ordinary_daily_rate(store_id, product_id) * uplift

    def expected_demand(
        self, store_id: StoreId, product_id: ProductId, first_day: date, days: float
    ) -> float:
        """Expected units sold over `days` days starting on `first_day` (may end mid-day)."""
        whole_days = math.floor(days)
        demand = sum(
            self.daily_rate(store_id, product_id, first_day + timedelta(days=offset))
            for offset in range(whole_days)
        )
        last_day = first_day + timedelta(days=whole_days)
        return demand + (days - whole_days) * self.daily_rate(store_id, product_id, last_day)

    def _uplift(self, promotion: Promotion | None) -> float:
        if promotion is None:
            return 1.0
        prior = self._uplift_of_earlier_promotions(promotion)
        sold = self._promotion_sold[promotion.id]
        expected = self._promotion_expected[promotion.id]
        return (prior * PRIOR_UPLIFT_WEIGHT_UNITS + sold) / (PRIOR_UPLIFT_WEIGHT_UNITS + expected)

    def _uplift_of_earlier_promotions(self, promotion: Promotion) -> float:
        """Pooled uplift of the other promotions of the same kind seen so far."""
        same_kind = [
            promotion_id
            for promotion_id, expected in self._promotion_expected.items()
            if promotion_id != promotion.id
            and expected > 0
            and self._promotion_kind.get(promotion_id) == promotion.kind
        ]
        expected = sum(self._promotion_expected[promotion_id] for promotion_id in same_kind)
        if expected == 0:
            return self._prior_uplift
        return sum(self._promotion_sold[promotion_id] for promotion_id in same_kind) / expected


def chance_of_selling_out(expected_demand: float, shelf_units: int) -> float:
    """Probability that Poisson demand with this mean is at least `shelf_units`.

    That is the chance the shelf ends the period empty, which is what an out-of-stock episode
    counts.
    """
    if shelf_units <= 0:
        return 1.0
    if expected_demand <= 0:
        return 0.0
    # Avoid float underflow in exp(-lambda) for very large means using continuity-corrected normal tail.
    if expected_demand > 700.0:
        z = (shelf_units - 0.5 - expected_demand) / math.sqrt(2.0 * expected_demand)
        return min(1.0, max(0.0, 0.5 * math.erfc(z)))
    chance_of_fewer = 0.0
    term = math.exp(-expected_demand)
    for units in range(shelf_units):
        chance_of_fewer += term
        term *= expected_demand / (units + 1)
    return max(0.0, 1.0 - chance_of_fewer)
