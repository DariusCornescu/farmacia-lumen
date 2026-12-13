"""Read-only SQLite access."""

import sqlite3
from collections.abc import Iterator

from app.config import DB_PATH


class DatabaseUnavailableError(RuntimeError):
    """Raised when the local SQLite database has not been built yet."""


def connect() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise DatabaseUnavailableError(
            f"Database not found at {DB_PATH}. Run 'python -m scripts.build_db' first."
        )
    # The API never writes. check_same_thread is off because FastAPI may run the
    # dependency and the endpoint on different worker threads.
    conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_connection() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def placeholders(values: tuple | list) -> str:
    """'?, ?, ?' for an IN clause."""
    return ", ".join("?" for _ in values)
