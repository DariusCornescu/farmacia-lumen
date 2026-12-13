"""Inactive members, card use and enrolments. The figures match the data exploration page."""

import pytest


def test_inactive_members_match_the_exploration(get):
    body = get("/customers/inactive")
    assert body["cutoff"] == "2026-08-02"
    assert (body["members_with_purchase"], body["never_bought"]) == (24_509, 1_491)
    assert (body["inactive"], body["inactive_pct"], body["inactive_one_visit"]) == (8_085, 33.0, 802)
    assert sum(row["members"] for row in body["by_age"]) == body["members_with_purchase"]


def test_a_county_whose_stores_closed_is_named_and_left_out_of_the_open_share(get):
    body = get("/customers/inactive")
    assert body["closed_counties"] == ["Hunedoara"]
    assert body["inactive_pct_open_counties"] == 31.2
    hunedoara = body["by_county"][0]
    assert (hunedoara["label"], hunedoara["inactive_pct"]) == ("Hunedoara", 100.0)
    assert hunedoara["note"]


def test_inactive_members_of_one_county(get):
    body = get("/customers/inactive", county="cluj")
    assert body["county"]["slug"] == "cluj"
    assert body["by_county"] == [] and body["inactive_pct_open_counties"] is None
    assert body["members_with_purchase"] < 24_509


def test_card_use_matches_the_exploration(get):
    body = get("/customers/card-split", months=18)
    assert (body["receipts_pct"], body["revenue_pct"]) == (45.8, 46.0)
    assert (body["basket_card"], body["basket_without"]) == (103.99, 103.38)
    assert len(body["monthly"]) == 18 and len(body["by_store"]) == 21
    shares = [row["receipts_pct"] for row in body["by_store"]]
    assert shares == sorted(shares)


def test_card_use_of_a_county_counts_its_stores(get, raw):
    body = get("/customers/card-split", months=6, county="cluj")
    assert {row["store"]["slug"] for row in body["by_store"]} == {"cluj-centru", "cluj-marasti"}
    months = tuple(body["period"]["months"])
    receipts = raw.execute(
        f"""SELECT COUNT(*) FROM bonuri b JOIN magazine m ON m.id = b.id_magazin
            WHERE m.judet = 'Cluj' AND substr(b.cand, 1, 7) IN ({", ".join("?" * len(months))})""",
        months,
    ).fetchone()[0]
    assert sum(row["receipts"] for row in body["by_store"]) == receipts


def test_enrolments_per_month_with_the_year_before(get, raw):
    short = get("/customers/enrollments", months=6)
    assert len(short["values"]) == 6 and short["total"] == sum(short["values"])
    previous = raw.execute(
        "SELECT COUNT(*) FROM clienti WHERE inscris_la BETWEEN '2025-05-01' AND '2025-10-31'"
    ).fetchone()[0]
    assert short["previous_total"] == previous
    assert short["change_pct"] == pytest.approx(100 * (short["total"] / previous - 1), abs=0.05)

    # At 18 months there is no non-overlapping prior-year window, so comparison is omitted.
    full = get("/customers/enrollments", months=18)
    assert len(full["values"]) == 18 and full["total"] == sum(full["values"])
    assert full["previous_total"] is None
    assert full["change_pct"] is None
