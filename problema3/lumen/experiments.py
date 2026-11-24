"""Ready-made combinations of policy, allocator and router, and a way to run them."""

from __future__ import annotations

from dataclasses import dataclass

from lumen.allocation import NeedBasedAllocator
from lumen.forecast import DemandEstimator, DemandModel
from lumen.metrics import Metrics, MetricsCollector
from lumen.picking import Allocator
from lumen.policies.base import RestockPolicy
from lumen.policies.baseline import BaselinePolicy
from lumen.policies.need_based import NeedBasedPolicy, NeedBasedSettings
from lumen.routing.aco import AcoRouter
from lumen.routing.base import Router
from lumen.routing.direct import DirectRouter
from lumen.scenario import Scenario
from lumen.shelf_life import SellThroughRule
from lumen.simulator import Simulator


@dataclass(frozen=True)
class Experiment:
    policy: RestockPolicy
    router: Router
    # None means the baseline depot rule: first in, first out, orders served in list order.
    allocator: Allocator | None = None


def baseline(router: Router | None = None, allocator: Allocator | None = None) -> Experiment:
    return Experiment(BaselinePolicy(), router or DirectRouter(), allocator)


def need_based(
    router: Router | None = None,
    estimator: DemandModel | None = None,
    sell_through: SellThroughRule = SellThroughRule(),
    settings: NeedBasedSettings = NeedBasedSettings(),
    allocator: Allocator | None = None,
) -> Experiment:
    """The need-based policy. Every argument replaces one of its parts with something else."""
    demand = estimator or DemandEstimator()
    return Experiment(
        policy=NeedBasedPolicy(demand, sell_through, settings),
        router=router or AcoRouter(),
        allocator=allocator or NeedBasedAllocator(demand, sell_through),
    )


def run(
    scenario: Scenario,
    experiment: Experiment,
    max_route_km: int | None = None,
    max_trucks: int | None = None,
) -> Metrics:
    collector = MetricsCollector()
    Simulator(
        scenario,
        experiment.policy,
        experiment.router,
        allocator=experiment.allocator,
        max_route_km=max_route_km,
        max_trucks=max_trucks,
        observers=(collector,),
    ).run()
    return collector.metrics
