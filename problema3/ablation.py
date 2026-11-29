"""Break the gain of the need-based policy into its parts.

Starting from the baseline, add one part at a time. Starting from the full policy, take one part
away at a time. Every variant runs on the same days, supplier receipts and demand.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from lumen import experiments
from lumen.domain import Delivery, StoreOrder
from lumen.experiments import Experiment
from lumen.forecast import DemandEstimator, MovingAverageEstimator
from lumen.inventory import LotStock
from lumen.metrics import Metrics
from lumen.picking import LotOrderAllocator, first_expired_first_out, first_in_first_out
from lumen.policies.need_based import NeedBasedSettings
from lumen.routing.aco import AcoRouter
from lumen.routing.direct import DirectRouter
from lumen.routing.nearest_neighbour import NearestNeighbourRouter
from lumen.scenario import Scenario, load_scenario
from lumen.shelf_life import SellThroughRule
from lumen.view import NetworkView

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "problema3.db"
DEFAULT_MAX_ROUTE_KM = 1300
LABEL_WIDTH = 46


class BaselineDepotRule:
    """First in, first out, with stores served in id order when stock is short."""

    def allocate(
        self, depot: LotStock, orders: Sequence[StoreOrder], view: NetworkView
    ) -> list[Delivery]:
        by_store_id = sorted(orders, key=lambda order: order.store_id)
        return LotOrderAllocator(first_in_first_out).allocate(depot, by_store_id, view)


@dataclass(frozen=True)
class Variant:
    label: str
    build: Callable[[], Experiment]
    max_trucks: int | None = None


BUILDING_UP = (
    Variant("Baseline", experiments.baseline),
    Variant(
        "+ earliest expiry first at the depot",
        lambda: experiments.baseline(allocator=LotOrderAllocator(first_expired_first_out)),
    ),
    Variant("+ multi-stop routes (ACO)", lambda: experiments.baseline(router=AcoRouter())),
    Variant(
        "+ both",
        lambda: experiments.baseline(
            router=AcoRouter(), allocator=LotOrderAllocator(first_expired_first_out)
        ),
    ),
)

TAKING_AWAY = (
    Variant("Full need-based policy", experiments.need_based),
    Variant(
        "- new forecast (7-day average instead)",
        lambda: experiments.need_based(estimator=MovingAverageEstimator()),
    ),
    Variant(
        "- skipping empty-shelf days in the forecast",
        lambda: experiments.need_based(estimator=DemandEstimator(skip_empty_shelf_days=False)),
    ),
    Variant(
        "- one unit kept on slow shelves",
        lambda: experiments.need_based(sell_through=SellThroughRule(presence_units=0)),
    ),
    Variant(
        "- allocation by need (FIFO, store id order)",
        lambda: experiments.need_based(allocator=BaselineDepotRule()),
    ),
    Variant(
        "- nearby stores joining a truck",
        lambda: experiments.need_based(settings=NeedBasedSettings(join_nearby_stores=False)),
    ),
    Variant(
        "- any shared truck (one trip per store)",
        lambda: experiments.need_based(
            router=DirectRouter(), settings=NeedBasedSettings(join_nearby_stores=False)
        ),
    ),
    Variant(
        "- ACO (nearest neighbour instead)",
        lambda: experiments.need_based(router=NearestNeighbourRouter()),
    ),
)

FLEET = (
    Variant("Full policy, 2 trucks a day", experiments.need_based, max_trucks=2),
    Variant("Full policy, 1 truck a day", experiments.need_based, max_trucks=1),
)

COLUMNS = (
    ("OOS", lambda m: m.out_of_stock_episodes),
    ("Km", lambda m: m.km_driven),
    ("Exp depot", lambda m: m.expired_units_depot),
    ("Exp stores", lambda m: m.expired_units_stores),
    ("Lost", lambda m: m.lost_sales_units),
    ("Trips", lambda m: m.trips),
    ("Max trucks", lambda m: m.most_trucks_in_a_day),
)


def format_header() -> str:
    return f"{'':<{LABEL_WIDTH}}" + "".join(f"{name:>11}" for name, _ in COLUMNS)


def format_row(label: str, metrics: Metrics) -> str:
    return f"{label:<{LABEL_WIDTH}}" + "".join(f"{value_of(metrics):>11,}" for _, value_of in COLUMNS)


def print_section(
    title: str, variants: Sequence[Variant], scenario: Scenario, max_route_km: int | None
) -> None:
    print(f"\n{title}")
    print(format_header())
    for variant in variants:
        metrics = experiments.run(scenario, variant.build(), max_route_km, variant.max_trucks)
        print(format_row(variant.label, metrics), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path")
    parser.add_argument(
        "--max-route-km",
        type=int,
        default=DEFAULT_MAX_ROUTE_KM,
        help="longest route one truck may drive; 0 means no limit",
    )
    args = parser.parse_args()
    if not args.db.exists():
        print(f"Database not found at {args.db}. Run prepare_db.py first.", file=sys.stderr)
        return 2

    scenario = load_scenario(args.db)
    max_route_km = args.max_route_km or None
    limit = "no route limit" if max_route_km is None else f"routes up to {max_route_km:,} km"
    print(f"{scenario.first_day} to {scenario.last_day}, {limit}, promotions not used")

    print_section("Starting from the baseline, adding one part", BUILDING_UP, scenario, max_route_km)
    print_section("Starting from the full policy, removing one part", TAKING_AWAY, scenario, max_route_km)
    print_section("Limited fleet", FLEET, scenario, max_route_km)
    return 0


if __name__ == "__main__":
    sys.exit(main())
