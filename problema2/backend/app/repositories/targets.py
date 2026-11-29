"""Monthly sales targets."""

import sqlite3


def monthly_targets(conn: sqlite3.Connection) -> dict[tuple[int, str], float]:
    """Target per (store id, 'YYYY-MM'). Store-months without a target are absent."""
    rows = conn.execute("SELECT id_magazin, luna, target_vanzari FROM target_lunar").fetchall()
    return {(store_id, month): target for store_id, month, target in rows}
