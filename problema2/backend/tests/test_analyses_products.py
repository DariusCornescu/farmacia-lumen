"""Products section: shelf prices per category, and profit and margin per category."""

import pytest


def test_price_bands_cover_every_product_once(get):
    body = get("/analyses/products")
    assert [band["label"] for band in body["bands"]] == ["sub 25", "25–50", "50–100", "100–200", "peste 200"]
    assert sum(row["products"] for row in body["prices"]) == 180
    for row in body["prices"]:
        assert sum(len(band) for band in row["bands"]) == row["products"]


def test_price_bands_match_the_exploration(get):
    prices = {row["category"]["slug"]: row for row in get("/analyses/products")["prices"]}
    otc = prices["medicamente-otc"]
    assert [len(band) for band in otc["bands"]] == [23, 21, 0, 0, 0]
    assert (otc["min_price"], otc["median_price"], otc["max_price"]) == (9.39, 24.69, 41.69)
    assert otc["median_change_pct"] == 5.8
    devices = prices["dispozitive-medicale"]
    assert [len(band) for band in devices["bands"]] == [3, 2, 4, 3, 4]


def test_products_in_a_band_are_sorted_by_price_and_belong_there(get):
    body = get("/analyses/products")
    for row in body["prices"]:
        for band, products in zip(body["bands"], row["bands"], strict=True):
            prices = [p["price"] for p in products]
            assert prices == sorted(prices)
            high = band["high"] if band["high"] is not None else float("inf")
            assert all(band["low"] <= price < high for price in prices)


def test_prices_are_national_but_profit_follows_the_scope(get):
    network = get("/analyses/products", months=6)
    county = get("/analyses/products", months=6, county="cluj")
    assert network["prices"] == county["prices"]
    assert sum(r["profit"] for r in county["profit"]) < sum(r["profit"] for r in network["profit"])


def test_profit_matches_the_kpis_and_comes_largest_first(get):
    body = get("/analyses/products", months=18)
    summary = get("/summary", months=18)
    total = sum(row["profit"] for row in body["profit"])
    assert total == pytest.approx(summary["kpis"]["profit"]["value"], abs=1)
    profits = [row["profit"] for row in body["profit"]]
    assert profits == sorted(profits, reverse=True)
    dermato = next(row for row in body["profit"] if row["category"]["slug"] == "dermato-cosmetice")
    assert dermato["margin_pct"] == 32.2


def test_margin_has_one_value_per_month_of_the_period(get):
    body = get("/analyses/products", months=3)
    assert len(body["months"]) == 3
    for series in body["margin"]:
        assert len(series["values"]) == 3
        assert all(20 < value < 45 for value in series["values"])
