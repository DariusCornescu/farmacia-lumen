"""Loyalty-card members. A member belongs to the county in their profile (clienti.judet)."""

import sqlite3
from dataclasses import dataclass

from app.db import placeholders


@dataclass(frozen=True)
class BirthYearCount:
    county: str
    birth_year: int | None
    members: int


@dataclass(frozen=True)
class CustomerSpend:
    birth_year: int | None
    category_id: int
    revenue: float


def birth_year_counts(conn: sqlite3.Connection, county: str | None = None) -> list[BirthYearCount]:
    """Members per county and birth year, optionally for one county."""
    county_filter, params = ("WHERE judet = ?", (county,)) if county else ("", ())
    rows = conn.execute(
        f"SELECT judet, an_nasterii, COUNT(*) FROM clienti {county_filter} GROUP BY 1, 2", params
    ).fetchall()
    return [BirthYearCount(*row) for row in rows]


def members_without_purchase(conn: sqlite3.Connection, county: str | None = None) -> int:
    county_filter, params = ("AND c.judet = ?", (county,)) if county else ("", ())
    return conn.execute(
        f"""SELECT COUNT(*) FROM clienti c
            WHERE NOT EXISTS (SELECT 1 FROM bonuri b WHERE b.id_client = c.id) {county_filter}""",
        params,
    ).fetchone()[0]


def spend_by_birth_year(
    conn: sqlite3.Connection, months: tuple[str, ...], county: str | None = None
) -> list[CustomerSpend]:
    """Net member spend per birth year and main category in the given months."""
    county_filter, county_params = ("AND county = ?", (county,)) if county else ("", ())
    rows = conn.execute(
        f"""SELECT birth_year, category_id, SUM(revenue) FROM agg_customer_sales
            WHERE month IN ({placeholders(months)}) {county_filter} GROUP BY 1, 2""",
        (*months, *county_params),
    ).fetchall()
    return [CustomerSpend(*row) for row in rows]
