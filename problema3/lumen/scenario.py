"""Everything the simulator replays that no policy controls: network, opening stock, supply, demand."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Protocol

from lumen.domain import (
    DistanceMatrix,
    Lot,
    LotId,
    LotQuantity,
    Product,
    ProductId,
    Promotion,
    Store,
    StoreId,
)


class DemandSource(Protocol):
    def units(self, day: date, store_id: StoreId, product_id: ProductId) -> int:
        """Units customers want to buy from this store on this day."""
        ...


class RecordedSalesDemand:
    """Demand equal to the logged sales.

    Logged sales were capped by the stock the baseline had on the shelf, so this is a lower bound
    on true demand.
    """

    def __init__(self, units_by_key: Mapping[tuple[date, StoreId, ProductId], int]) -> None:
        self._units_by_key = dict(units_by_key)

    def units(self, day: date, store_id: StoreId, product_id: ProductId) -> int:
        return self._units_by_key.get((day, store_id, product_id), 0)


@dataclass(frozen=True)
class Scenario:
    first_day: date
    last_day: date
    products: tuple[Product, ...]
    stores: tuple[Store, ...]
    distances: DistanceMatrix
    truck_capacity_units: int
    opening_depot_stock: tuple[LotQuantity, ...]
    opening_store_stock: Mapping[StoreId, tuple[LotQuantity, ...]]
    supplier_receipts: Mapping[date, tuple[LotQuantity, ...]]
    promotions: tuple[Promotion, ...]
    demand: DemandSource

    def days(self) -> Iterator[date]:
        day = self.first_day
        while day <= self.last_day:
            yield day
            day += timedelta(days=1)


def load_scenario(db_path: Path) -> Scenario:
    connection = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        return _read_scenario(connection)
    finally:
        connection.close()


def _read_scenario(connection: sqlite3.Connection) -> Scenario:
    lots = _read_lots(connection)
    opening_day = _single_date(connection, "SELECT min(data) FROM magazin_stoc_log")
    return Scenario(
        first_day=opening_day + timedelta(days=1),
        last_day=_single_date(connection, "SELECT max(data) FROM vanzari_log"),
        products=_read_products(connection),
        stores=_read_stores(connection),
        distances=_read_distances(connection),
        truck_capacity_units=_read_truck_capacity(connection),
        opening_depot_stock=_read_opening_depot_stock(connection, lots),
        opening_store_stock=_read_opening_store_stock(connection, lots, opening_day),
        supplier_receipts=_read_supplier_receipts(connection, lots),
        promotions=_read_promotions(connection),
        demand=_read_recorded_sales(connection),
    )


def _single_date(connection: sqlite3.Connection, query: str) -> date:
    return date.fromisoformat(connection.execute(query).fetchone()[0])


def _read_lots(connection: sqlite3.Connection) -> dict[LotId, Lot]:
    rows = connection.execute(
        "SELECT id, id_produs, data_intrare_depozit, data_expirare FROM loturi"
    )
    return {
        lot_id: Lot(lot_id, product_id, date.fromisoformat(entry), date.fromisoformat(expiry))
        for lot_id, product_id, entry, expiry in rows
    }


def _read_products(connection: sqlite3.Connection) -> tuple[Product, ...]:
    rows = connection.execute(
        "SELECT id, nume, termen_valabilitate_zile, bucati_per_bax FROM produse ORDER BY id"
    )
    return tuple(Product(*row) for row in rows)


def _read_stores(connection: sqlite3.Connection) -> tuple[Store, ...]:
    rows = connection.execute("SELECT id, nume, capacitate_bucati FROM magazine ORDER BY id")
    return tuple(Store(*row) for row in rows)


def _read_distances(connection: sqlite3.Connection) -> DistanceMatrix:
    rows = connection.execute("SELECT id_de_la, id_pana_la, km FROM distante")
    return DistanceMatrix({(origin, destination): km for origin, destination, km in rows})


def _read_truck_capacity(connection: sqlite3.Connection) -> int:
    return connection.execute("SELECT capacitate_camion_bucati FROM depozit").fetchone()[0]


def _read_opening_depot_stock(
    connection: sqlite3.Connection, lots: Mapping[LotId, Lot]
) -> tuple[LotQuantity, ...]:
    rows = connection.execute(
        "SELECT id_lot, cantitate FROM depozit_log WHERE tip = 'sold_deschidere' ORDER BY id"
    )
    return tuple(LotQuantity(lots[lot_id], units) for lot_id, units in rows)


def _read_opening_store_stock(
    connection: sqlite3.Connection, lots: Mapping[LotId, Lot], opening_day: date
) -> dict[StoreId, tuple[LotQuantity, ...]]:
    rows = connection.execute(
        "SELECT id_magazin, id_lot, cantitate FROM magazin_stoc_log WHERE data = ?",
        (opening_day.isoformat(),),
    )
    by_store: dict[StoreId, list[LotQuantity]] = defaultdict(list)
    for store_id, lot_id, units in rows:
        by_store[store_id].append(LotQuantity(lots[lot_id], units))
    return {store_id: tuple(held) for store_id, held in by_store.items()}


def _read_supplier_receipts(
    connection: sqlite3.Connection, lots: Mapping[LotId, Lot]
) -> dict[date, tuple[LotQuantity, ...]]:
    # Orders the supplier did not deliver at all are logged with no lot and zero units.
    rows = connection.execute(
        "SELECT data, id_lot, cantitate FROM depozit_log "
        "WHERE tip = 'receptie_furnizor' AND id_lot IS NOT NULL ORDER BY id"
    )
    by_day: dict[date, list[LotQuantity]] = defaultdict(list)
    for day, lot_id, units in rows:
        by_day[date.fromisoformat(day)].append(LotQuantity(lots[lot_id], units))
    return {day: tuple(received) for day, received in by_day.items()}


def _read_promotions(connection: sqlite3.Connection) -> tuple[Promotion, ...]:
    product_ids: dict[int, set[ProductId]] = defaultdict(set)
    for promotion_id, product_id in connection.execute(
        "SELECT id_oferta, id_produs FROM oferte_produse"
    ):
        product_ids[promotion_id].add(product_id)
    rows = connection.execute("SELECT id, nume, tip, valoare, inceput, sfarsit FROM oferte")
    return tuple(
        Promotion(
            id=promotion_id,
            name=name,
            kind=kind,
            value=value,
            start=date.fromisoformat(start),
            end=date.fromisoformat(end),
            product_ids=frozenset(product_ids[promotion_id]),
        )
        for promotion_id, name, kind, value, start, end in rows
    )


def _read_recorded_sales(connection: sqlite3.Connection) -> RecordedSalesDemand:
    rows = connection.execute("SELECT data, id_magazin, id_produs, cantitate FROM vanzari_log")
    return RecordedSalesDemand(
        {
            (date.fromisoformat(day), store_id, product_id): units
            for day, store_id, product_id, units in rows
        }
    )
