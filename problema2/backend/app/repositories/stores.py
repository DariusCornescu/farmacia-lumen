"""Store master data."""

import sqlite3
from datetime import date

from app.domain.rules import slugify
from app.domain.scope import Store, make_store_slug, short_store_name


def load_stores(conn: sqlite3.Connection) -> list[Store]:
    rows = conn.execute(
        """SELECT id, nume, oras, judet, adresa, lat, lon, metri_patrati, nr_angajati, deschis_la, inchis_la
           FROM magazine ORDER BY id"""
    ).fetchall()
    return [
        Store(
            id=row["id"],
            slug=make_store_slug(row["nume"]),
            name=short_store_name(row["nume"]),
            city=row["oras"],
            county=row["judet"],
            county_slug=slugify(row["judet"]),
            address=row["adresa"],
            lat=row["lat"],
            lon=row["lon"],
            sqm=row["metri_patrati"],
            staff=row["nr_angajati"],
            opened=date.fromisoformat(row["deschis_la"]),
            closed=date.fromisoformat(row["inchis_la"]) if row["inchis_la"] else None,
        )
        for row in rows
    ]
