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


@dataclass(frozen=True)
class ProductPrice:
    id: int
    name: str
    category_id: int
    category: str
    first: float
    current: float


def product_prices(conn: sqlite3.Connection, first_day: str) -> list[ProductPrice]:
    """Shelf price without VAT at the start of the data and the price in force at its end."""
    rows = conn.execute(
        """SELECT pc.product_id, pc.product_name, pc.category_id, pc.category,
                  MAX(CASE WHEN p.de_la = ? THEN p.pret_fara_tva END) AS first,
                  MAX(CASE WHEN p.pana_la IS NULL THEN p.pret_fara_tva END) AS current
           FROM preturi p JOIN v_product_category pc ON pc.product_id = p.id_produs
           GROUP BY 1, 2, 3, 4""",
        (first_day,),
    ).fetchall()
    return [ProductPrice(*row) for row in rows if row["first"] is not None and row["current"] is not None]
