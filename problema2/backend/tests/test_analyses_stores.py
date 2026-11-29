"""Stores section: monthly revenue per square metre and per employee."""

import pytest


def test_revenue_is_spread_over_the_months_each_store_was_open(get, raw):
    body = get("/analyses/stores", months=18)
    baneasa = next(row for row in body["rows"] if row["store"]["slug"] == "baneasa")
    revenue = raw.execute("SELECT SUM(revenue) FROM agg_sales WHERE store_id = 1").fetchone()[0]
    # Open all 549 days of the data: 549 / 30.4375 months.
    assert baneasa["active_months"] == pytest.approx(18.04, abs=0.01)
    assert baneasa["per_sqm"] == pytest.approx(revenue / (549 / 30.4375) / 210, rel=1e-4)
    assert baneasa["per_staff"] == pytest.approx(revenue / (549 / 30.4375) / 9, rel=1e-4)


def test_a_store_opened_inside_the_period_counts_only_its_open_months(get):
    marasti = get("/analyses/stores", store="cluj-marasti", months=18)["rows"][0]
    # Opened on 16.03.2026: 230 days to the end of October.
    assert marasti["active_months"] == pytest.approx(230 / 30.4375, abs=0.01)


def test_a_store_closed_all_period_has_no_figures_and_no_rank(get):
    body = get("/analyses/stores", months=3)
    deva = next(row for row in body["rows"] if row["store"]["slug"] == "deva")
    assert deva["per_sqm"] is None and deva["rank_sqm"] is None
    assert body["rows"][-1]["store"]["slug"] == "deva"
    assert body["ranked_stores"] == 20


def test_rows_go_from_the_highest_revenue_per_square_metre(get):
    rows = [row for row in get("/analyses/stores")["rows"] if row["per_sqm"] is not None]
    values = [row["per_sqm"] for row in rows]
    assert values == sorted(values, reverse=True)
    assert [row["rank_sqm"] for row in rows] == list(range(1, len(rows) + 1))


def test_ranks_and_medians_stay_network_wide_in_a_county(get):
    network = get("/analyses/stores", months=6)
    county = get("/analyses/stores", months=6, county="cluj")
    assert county["network_median_per_sqm"] == network["network_median_per_sqm"]
    ranks = {row["store"]["slug"]: row["rank_sqm"] for row in network["rows"]}
    for row in county["rows"]:
        assert row["rank_sqm"] == ranks[row["store"]["slug"]]
