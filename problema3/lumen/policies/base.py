"""Interface every restocking policy implements."""

from __future__ import annotations

from typing import Protocol

from lumen.domain import StoreOrder
from lumen.view import NetworkView


class RestockPolicy(Protocol):
    def plan(self, view: NetworkView) -> list[StoreOrder]:
        """Return today's orders, one per store at most.

        The view shows the network after the morning scrap and the supplier receipt, before any
        delivery. List the most urgent order first: when the fleet is too small for all of
        them, the simulator sets the last ones aside, and the baseline allocator serves the
        depot's stock in list order.
        """
        ...
