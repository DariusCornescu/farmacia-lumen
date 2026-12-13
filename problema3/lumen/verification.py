"""Compare a simulated baseline run with the logs stored in the database, row by row."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from lumen.domain import Delivery, LocationId, LotQuantity, ProductId, Route, StoreId, StoreOrder
from lumen.events import SimulationObserver
from lumen.policies.baseline import HISTORY_WINDOW_DAYS, is_delivery_day
from lumen.view import NetworkView

Records = dict[Hashable, object]

MAX_EXAMPLES = 5


@dataclass(frozen=True)
class LogSnapshot:
    """The same facts, keyed the same way, whether they come from the database or a run."""

    decisions: Records  # (day, store, product) -> (stock, units sold in 7 days, requested, sent)
    shipments: Records  # (day, store, product, lot) -> units
    routes: Records  # (day, position in day) -> (path, km, units)
    scrap: Records  # (day, location, product, lot) -> units
    closing_stock: Records  # (day, store, product, lot) -> units
    sales: Records  # (day, store, product) -> units


@dataclass(frozen=True)
class CheckResult:
    name: str
    logged_rows: int
    simulated_rows: int
    missing: tuple[Hashable, ...]
    unexpected: tuple[Hashable, ...]
    different: tuple[tuple[Hashable, object, object], ...]

    @property
    def passed(self) -> bool:
        return not (self.missing or self.unexpected or self.different)


class LogRecorder(SimulationObserver):
    """Collects what a baseline run did, in the shape of the database logs."""

    def __init__(self) -> None:
        self._planned: dict[tuple[str, StoreId, ProductId], tuple[int, int, int]] = {}
        self._sent: dict[tuple[str, StoreId, ProductId], int] = defaultdict(int)
        self._routes_per_day: dict[str, int] = defaultdict(int)
        self._shipments: Records = {}
        self._routes: Records = {}
        self._scrap: Records = {}
        self._closing_stock: Records = {}
        self._sales: Records = {}

    def snapshot(self) -> LogSnapshot:
        decisions: Records = {
            key: (stock, units_sold, requested, self._sent.get(key, 0))
            for key, (stock, units_sold, requested) in self._planned.items()
        }
        return LogSnapshot(
            decisions=decisions,
            shipments=self._shipments,
            routes=self._routes,
            scrap=self._scrap,
            closing_stock=self._closing_stock,
            sales=self._sales,
        )

    def on_expired_scrapped(self, day: date, location_id: LocationId, scrapped: LotQuantity) -> None:
        key = (day.isoformat(), location_id, scrapped.lot.product_id, scrapped.lot.id)
        self._scrap[key] = scrapped.units

    def on_orders_planned(self, view: NetworkView, orders: Sequence[StoreOrder]) -> None:
        requested = {
            (order.store_id, line.product_id): line.units for order in orders for line in order.lines
        }
        day = view.day.isoformat()
        for store in view.stores:
            if not is_delivery_day(view.day_index, store.id):
                continue
            for product in view.products:
                self._planned[(day, store.id, product.id)] = (
                    view.store_units(store.id, product.id),
                    view.units_sold_in_last(HISTORY_WINDOW_DAYS, store.id, product.id),
                    requested.get((store.id, product.id), 0),
                )

    def on_delivered(self, day: date, delivery: Delivery) -> None:
        for line in delivery.lines:
            self._sent[(day.isoformat(), delivery.store_id, line.product_id)] += line.sent
            for pick in line.picked:
                key = (day.isoformat(), delivery.store_id, line.product_id, pick.lot.id)
                self._shipments[key] = pick.units

    def on_route_driven(self, day: date, route: Route, km: int) -> None:
        position = self._routes_per_day[day.isoformat()]
        self._routes_per_day[day.isoformat()] += 1
        path = "-".join(str(location) for location in (0, *(s.store_id for s in route.stops), 0))
        self._routes[(day.isoformat(), position)] = (path, km, route.units)

    def on_sold(
        self, day: date, store_id: StoreId, product_id: ProductId, demand: int, sold: int
    ) -> None:
        if sold > 0:
            self._sales[(day.isoformat(), store_id, product_id)] = sold

    def on_day_closed(self, view: NetworkView) -> None:
        day = view.day.isoformat()
        for store in view.stores:
            for product in view.products:
                for held in view.store_lots(store.id, product.id):
                    self._closing_stock[(day, store.id, product.id, held.lot.id)] = held.units


def read_logged_snapshot(db_path: Path, first_day: date) -> LogSnapshot:
    connection = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        return LogSnapshot(
            decisions=_keyed(
                connection,
                "SELECT data, id_magazin, id_produs, stoc_magazin, vanzari_7z, cantitate_ceruta, "
                "cantitate_trimisa FROM algorithm_log",
                key_columns=3,
            ),
            shipments=_keyed(
                connection,
                "SELECT data, id_magazin, id_produs, id_lot, sum(cantitate) FROM depozit_log "
                "WHERE tip = 'livrare_magazin' GROUP BY 1, 2, 3, 4",
                key_columns=4,
            ),
            routes=_read_logged_routes(connection),
            scrap=_keyed(
                connection,
                "SELECT data, id_locatie, id_produs, id_lot, sum(cantitate) FROM casari "
                "GROUP BY 1, 2, 3, 4",
                key_columns=4,
            ),
            closing_stock=_keyed(
                connection,
                "SELECT data, id_magazin, id_produs, id_lot, cantitate FROM magazin_stoc_log "
                "WHERE data >= ?",
                key_columns=4,
                params=(first_day.isoformat(),),
            ),
            sales=_keyed(
                connection,
                "SELECT data, id_magazin, id_produs, cantitate FROM vanzari_log",
                key_columns=3,
            ),
        )
    finally:
        connection.close()


def compare_snapshots(logged: LogSnapshot, simulated: LogSnapshot) -> list[CheckResult]:
    return [
        _compare("algorithm_log (stock, 7-day sales, requested, sent)", logged.decisions, simulated.decisions),
        _compare("depozit_log deliveries, per lot", logged.shipments, simulated.shipments),
        _compare("curse (path, km, units)", logged.routes, simulated.routes),
        _compare("casari, per lot and location", logged.scrap, simulated.scrap),
        _compare("magazin_stoc_log closing stock, per lot", logged.closing_stock, simulated.closing_stock),
        _compare("vanzari_log", logged.sales, simulated.sales),
    ]


def format_check(result: CheckResult) -> str:
    status = "OK  " if result.passed else "DIFF"
    lines = [
        f"[{status}] {result.name}: {result.logged_rows:,} logged rows, "
        f"{result.simulated_rows:,} simulated rows"
    ]
    if result.passed:
        return lines[0]
    lines.append(
        f"       missing {len(result.missing):,}, unexpected {len(result.unexpected):,}, "
        f"different {len(result.different):,}"
    )
    lines.extend(f"       missing in simulation: {key}" for key in result.missing[:MAX_EXAMPLES])
    lines.extend(f"       not in the logs: {key}" for key in result.unexpected[:MAX_EXAMPLES])
    lines.extend(
        f"       {key}: logged {logged}, simulated {simulated}"
        for key, logged, simulated in result.different[:MAX_EXAMPLES]
    )
    return "\n".join(lines)


def _keyed(
    connection: sqlite3.Connection,
    query: str,
    key_columns: int,
    params: tuple[object, ...] = (),
) -> Records:
    records: Records = {}
    for row in connection.execute(query, params):
        value = row[key_columns:]
        records[row[:key_columns]] = value[0] if len(value) == 1 else value
    return records


def _read_logged_routes(connection: sqlite3.Connection) -> Records:
    routes: Records = {}
    position_in_day: dict[str, int] = defaultdict(int)
    for day, path, km, units in connection.execute(
        "SELECT data, traseu, km, bucati FROM curse ORDER BY id"
    ):
        routes[(day, position_in_day[day])] = (path, km, units)
        position_in_day[day] += 1
    return routes


def _compare(name: str, logged: Mapping[Hashable, object], simulated: Mapping[Hashable, object]) -> CheckResult:
    shared = logged.keys() & simulated.keys()
    return CheckResult(
        name=name,
        logged_rows=len(logged),
        simulated_rows=len(simulated),
        missing=tuple(sorted(logged.keys() - simulated.keys())),
        unexpected=tuple(sorted(simulated.keys() - logged.keys())),
        different=tuple(
            (key, logged[key], simulated[key]) for key in sorted(shared) if logged[key] != simulated[key]
        ),
    )
