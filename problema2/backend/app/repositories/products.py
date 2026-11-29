"""Product categories."""

import sqlite3
from dataclasses import dataclass

from app.domain.rules import slugify


@dataclass(frozen=True)
class Category:
    id: int
    slug: str
    name: str


def main_categories(conn: sqlite3.Connection) -> list[Category]:
    rows = conn.execute("SELECT id, nume FROM categorii WHERE id_parinte IS NULL ORDER BY id").fetchall()
    return [Category(row["id"], slugify(row["nume"]), row["nume"]) for row in rows]


def find_category(conn: sqlite3.Connection, slug: str | None) -> Category | None:
    """Main category for a slug; None when no slug is given. Raises LookupError for an unknown slug."""
    if not slug:
        return None
    match = next((c for c in main_categories(conn) if c.slug == slug), None)
    if match is None:
        raise LookupError(f"unknown category '{slug}'")
    return match
