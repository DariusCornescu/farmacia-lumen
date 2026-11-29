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


@dataclass(frozen=True)
class MemberVisits:
    county: str
    birth_year: int | None
    last_day: str
    visits: int


@dataclass(frozen=True)
class CardMonth:
    store_id: int
    month: str
    has_card: bool
    value: float


def member_visits(conn: sqlite3.Connection, county: str | None = None) -> list[MemberVisits]:
    """Members who bought at least once, with their last purchase day and number of receipts."""
    county_filter, params = ("WHERE c.judet = ?", (county,)) if county else ("", ())
    rows = conn.execute(
        f"""SELECT c.judet, c.an_nasterii, v.last_day, v.visits
            FROM agg_member_visits v JOIN clienti c ON c.id = v.client_id {county_filter}""",
        params,
    ).fetchall()
    return [MemberVisits(*row) for row in rows]


def enrollments_by_month(
    conn: sqlite3.Connection, months: tuple[str, ...], county: str | None = None
) -> dict[str, int]:
    """New members per month of enrolment."""
    county_filter, county_params = ("AND judet = ?", (county,)) if county else ("", ())
    rows = conn.execute(
        f"""SELECT substr(inscris_la, 1, 7), COUNT(*) FROM clienti
            WHERE substr(inscris_la, 1, 7) IN ({placeholders(months)}) {county_filter} GROUP BY 1""",
        (*months, *county_params),
    ).fetchall()
    return dict(rows)


def card_receipts(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> list[CardMonth]:
    """Receipts per store and month, with and without a loyalty card."""
    rows = conn.execute(
        f"""SELECT store_id, month, has_card, SUM(receipts) FROM agg_receipts
            WHERE store_id IN ({placeholders(store_ids)}) AND month IN ({placeholders(months)})
            GROUP BY 1, 2, 3""",
        (*store_ids, *months),
    ).fetchall()
    return [CardMonth(row[0], row[1], bool(row[2]), row[3]) for row in rows]


def card_revenue(
    conn: sqlite3.Connection, store_ids: tuple[int, ...], months: tuple[str, ...]
) -> list[CardMonth]:
    """Net revenue per store and month, with and without a loyalty card."""
    rows = conn.execute(
        f"""SELECT store_id, month, has_card, SUM(revenue) FROM agg_sales
            WHERE store_id IN ({placeholders(store_ids)}) AND month IN ({placeholders(months)})
            GROUP BY 1, 2, 3""",
        (*store_ids, *months),
    ).fetchall()
    return [CardMonth(row[0], row[1], bool(row[2]), row[3]) for row in rows]
