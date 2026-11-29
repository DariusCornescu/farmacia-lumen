"""Stock tables for the API, rebuilt from movements once when the database is built.

agg_stock_month     one row per store, product and month the store was open: open days,
                    days out of stock and units sold.
agg_stock_snapshot  one row per open store and product at the end of the data: current stock,
                    daily demand, delivery cycle and the seasonal index for the next month.
"""

import sqlite3
import statistics
from collections import defaultdict
from datetime import date, timedelta

from app.config import DATA_END, DATA_START
from app.domain import stock as rules
from app.domain.periods import month_bounds, month_key

CREATE_MONTH_TABLE = """
CREATE TABLE agg_stock_month (
    store_id INTEGER NOT NULL, product_id INTEGER NOT NULL, month TEXT NOT NULL,
    open_days INTEGER NOT NULL, out_days INTEGER NOT NULL, units INTEGER NOT NULL,
    PRIMARY KEY (store_id, product_id, month)
)"""

CREATE_SNAPSHOT_TABLE = """
CREATE TABLE agg_stock_snapshot (
    store_id INTEGER NOT NULL, product_id INTEGER NOT NULL, stock INTEGER NOT NULL,
    rate_short REAL NOT NULL, rate_long REAL NOT NULL, rate REAL NOT NULL,
    out_short INTEGER NOT NULL, out_long INTEGER NOT NULL,
    season_index REAL NOT NULL, cycle_days REAL NOT NULL, cycle_is_store_median INTEGER NOT NULL,
    PRIMARY KEY (store_id, product_id)
)"""

Pair = tuple[int, int]


def by_day(rows) -> dict[Pair, dict[date, int]]:
    grouped: dict[Pair, dict[date, int]] = defaultdict(lambda: defaultdict(int))
    for store_id, product_id, day, quantity in rows:
        grouped[(store_id, product_id)][date.fromisoformat(day)] += quantity
    return grouped


def load_movements(
    conn: sqlite3.Connection,
) -> tuple[dict[Pair, dict[date, int]], dict[Pair, dict[date, int]]]:
    """Units sold per day, and net stock movement per day (receipts minus sales)."""
    sales = by_day(
        conn.execute(
            """SELECT b.id_magazin, v.id_produs, date(b.cand), SUM(v.cantitate)
               FROM vanzari v JOIN bonuri b ON b.id = v.id_bon GROUP BY 1, 2, 3"""
        )
    )
    movements = by_day(
        conn.execute("SELECT id_magazin, id_produs, data, SUM(cantitate) FROM receptii GROUP BY 1, 2, 3")
    )
    for pair, days in sales.items():
        for day, units in days.items():
            movements[pair][day] -= units
    return sales, movements


def network_closed_days(conn: sqlite3.Connection) -> set[date]:
    """Days with no receipt anywhere in the network (public holidays)."""
    trading = {date.fromisoformat(row[0]) for row in conn.execute("SELECT DISTINCT date(cand) FROM bonuri")}
    return {day for day in rules.days_between(DATA_START, DATA_END) if day not in trading}


def sunday_closed_stores(conn: sqlite3.Connection) -> set[int]:
    rows = conn.execute(
        "SELECT id_magazin FROM bonuri GROUP BY id_magazin HAVING SUM(strftime('%w', cand) = '0') = 0"
    )
    return {row[0] for row in rows}


def season_index_next_month(conn: sqlite3.Connection) -> dict[int, float]:
    """Per subcategory: daily sales in the month after the data, a year earlier, over the average day of
    the last twelve months. Above 1 means that month sells more than usual."""
    next_year, next_month = (
        (DATA_END.year + 1, 1) if DATA_END.month == 12 else (DATA_END.year, DATA_END.month + 1)
    )
    first = date(next_year - 1, next_month, 1)
    reference = month_key(first.year, first.month)
    rows = conn.execute(
        """SELECT pc.subcategory_id, substr(b.cand, 1, 7), SUM(v.cantitate)
           FROM vanzari v JOIN bonuri b ON b.id = v.id_bon
           JOIN v_product_category pc ON pc.product_id = v.id_produs
           WHERE date(b.cand) >= ? GROUP BY 1, 2""",
        (first.isoformat(),),
    )
    per_day: dict[int, dict[str, float]] = defaultdict(dict)
    for subcategory, month, units in rows:
        first_day, last_day = month_bounds(month)
        per_day[subcategory][month] = units / ((last_day - first_day).days + 1)
    return {
        subcategory: round(months[reference] / statistics.mean(months.values()), 3)
        for subcategory, months in per_day.items()
        if reference in months and statistics.mean(months.values()) > 0
    }


def store_open_dates(conn: sqlite3.Connection) -> dict[int, tuple[date, date | None]]:
    rows = conn.execute("SELECT id, deschis_la, inchis_la FROM magazine")
    return {
        store_id: (date.fromisoformat(opened), date.fromisoformat(closed) if closed else None)
        for store_id, opened, closed in rows
    }


def build_stock_tables(conn: sqlite3.Connection) -> None:
    open_dates = store_open_dates(conn)
    closed_days = network_closed_days(conn)
    sunday_closed = sunday_closed_stores(conn)
    sales, movements = load_movements(conn)
    deliveries: dict[Pair, list[date]] = defaultdict(list)
    for store_id, product_id, day in conn.execute(
        "SELECT id_magazin, id_produs, data FROM receptii WHERE tip = 'livrare' ORDER BY data"
    ):
        deliveries[(store_id, product_id)].append(date.fromisoformat(day))
    subcategory_of = dict(conn.execute("SELECT product_id, subcategory_id FROM v_product_category"))
    season_index = season_index_next_month(conn)

    def opener(store_id: int):
        opened, closed = open_dates[store_id]

        def is_open(day: date) -> bool:
            if day < opened or (closed is not None and day > closed):
                return False
            if day in closed_days:
                return False
            return not (store_id in sunday_closed and day.weekday() == 6)

        return is_open

    history_start = DATA_START - timedelta(days=1)
    month_rows = []
    histories: dict[Pair, dict[date, int]] = {}
    for pair, moves in movements.items():
        store_id, product_id = pair
        history = rules.closing_stock(moves, history_start, DATA_END)
        histories[pair] = history
        is_open = opener(store_id)
        totals: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
        for day in rules.days_between(DATA_START, DATA_END):
            if not is_open(day):
                continue
            month = totals[month_key(day.year, day.month)]
            month[0] += 1
            month[1] += rules.is_out_of_stock(day, history, sales[pair])
            month[2] += sales[pair].get(day, 0)
        month_rows += [(store_id, product_id, month, *values) for month, values in totals.items()]

    short_window = rules.days_between(DATA_END - timedelta(days=rules.SHORT_WINDOW_DAYS - 1), DATA_END)
    long_window = rules.days_between(DATA_END - timedelta(days=rules.LONG_WINDOW_DAYS - 1), DATA_END)
    snapshot = []
    for store_id, product_id, stock in conn.execute(
        "SELECT s.id_magazin, s.id_produs, s.stoc FROM magazin_stoc s JOIN magazine m ON m.id = s.id_magazin "
        "WHERE m.inchis_la IS NULL"
    ):
        pair = (store_id, product_id)
        history = histories.get(pair) or rules.closing_stock({}, history_start, DATA_END)
        open_share = 6 / 7 if store_id in sunday_closed else 1.0
        short = rules.window_demand(short_window, history, sales[pair], opener(store_id), open_share)
        long = rules.window_demand(long_window, history, sales[pair], opener(store_id), open_share)
        snapshot.append(
            [
                store_id,
                product_id,
                stock,
                round(short.per_day, 3),
                round(long.per_day, 3),
                round(rules.blended_rate(short.per_day, long.per_day), 3),
                short.out_of_stock_days,
                long.out_of_stock_days,
                season_index.get(subcategory_of[product_id], 1.0),
                rules.delivery_cycle(deliveries[pair], DATA_END),
                0,
            ]
        )

    # A product with too few deliveries takes the median cycle of its store.
    store_cycles: dict[int, list[float]] = defaultdict(list)
    for row in snapshot:
        if row[9] is not None:
            store_cycles[row[0]].append(row[9])
    for row in snapshot:
        if row[9] is None:
            cycles = store_cycles[row[0]]
            row[9] = statistics.median(cycles) if cycles else rules.DEFAULT_CYCLE_DAYS
            row[10] = 1

    conn.execute(CREATE_MONTH_TABLE)
    conn.executemany("INSERT INTO agg_stock_month VALUES (?, ?, ?, ?, ?, ?)", month_rows)
    conn.execute(CREATE_SNAPSHOT_TABLE)
    conn.executemany("INSERT INTO agg_stock_snapshot VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", snapshot)
    conn.commit()
