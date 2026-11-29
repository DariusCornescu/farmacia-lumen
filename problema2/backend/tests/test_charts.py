"""Chart endpoints."""

import pytest

MONTHLY_PATHS = [
    "/charts/revenue-monthly",
    "/charts/margin-monthly",
    "/charts/receipts-monthly",
    "/charts/basket-monthly",
    "/charts/units-monthly",
]


@pytest.mark.parametrize("path", MONTHLY_PATHS)
@pytest.mark.parametrize("months", [3, 6, 18])
def test_monthly_series_return_only_the_selected_period(get, path, months):
    body = get(path, months=months)
    assert [p["month"] for p in body["points"]] == body["period"]["months"]
    assert len(body["points"]) == months


def test_revenue_monthly_matches_the_analysis(get):
    points = {p["month"]: p for p in get("/charts/revenue-monthly", months=18)["points"]}
    assert round(points["2025-12"]["revenue"]) == 3_079_091
    assert round(points["2025-06"]["revenue"]) == 2_370_297
    assert sum(p["revenue"] for p in points.values()) == pytest.approx(47_680_504.42, abs=0.05)
    assert sum(p["target"] for p in points.values()) == 50_317_000


def test_category_filter_hides_the_target_line(get):
    points = get("/charts/revenue-monthly", months=3, category="suplimente")["points"]
    assert all(p["target"] is None for p in points)
    assert all(p["revenue"] > 0 for p in points)


def test_receipts_and_basket_are_consistent(get):
    revenue = get("/charts/revenue-monthly", months=18)["points"]
    receipts = get("/charts/receipts-monthly", months=18)["points"]
    basket = get("/charts/basket-monthly", months=18)["points"]
    assert sum(p["value"] for p in receipts) == 459_959
    assert basket[0]["value"] == pytest.approx(revenue[0]["revenue"] / receipts[0]["value"], abs=0.01)
    assert basket[0]["value"] == 98.25
    assert basket[-1]["value"] == 102.79


def test_margin_stays_in_a_plausible_range(get):
    values = [p["value"] for p in get("/charts/margin-monthly", months=18)["points"]]
    assert all(25 < value < 36 for value in values)


def test_categories_by_revenue_match_the_analysis(get):
    body = get("/charts/categories", months=18, metric="revenue")
    assert body["level"] == "category"
    assert [row["name"] for row in body["rows"]][:2] == ["Dermato-cosmetice", "Suplimente"]
    assert round(body["rows"][0]["revenue"]) == 14_322_841
    assert sum(row["share_pct"] for row in body["rows"]) == pytest.approx(100, abs=0.3)


def test_categories_by_units_put_supplements_first(get):
    body = get("/charts/categories", months=18, metric="units")
    assert body["rows"][0]["name"] == "Suplimente"


def test_selected_category_breaks_down_into_subcategories(get):
    body = get("/charts/categories", months=18, category="mama-si-copil")
    assert body["level"] == "subcategory"
    assert {row["name"] for row in body["rows"]} == {"Lapte praf", "Scutece", "Îngrijire bebeluș"}


def test_target_attainment_by_store_then_by_month(get):
    network = get("/charts/target-attainment", months=18)
    assert network["mode"] == "by_store"
    assert len(network["rows"]) == 21
    assert network["rows"][-1]["key"] == "constanta-tomis-nord"

    galati = get("/charts/target-attainment", months=18, store="galati")
    assert galati["mode"] == "by_month"
    august = next(row for row in galati["rows"] if row["key"] == "2025-08")
    assert august["attainment_pct"] == 31.6
    assert august["status"] == "below"


def test_single_store_county_shows_attainment_by_month(get):
    assert get("/charts/target-attainment", months=6, county="sibiu")["mode"] == "by_month"


def test_closed_store_is_absent_from_recent_attainment(get):
    keys = {row["key"] for row in get("/charts/target-attainment", months=3)["rows"]}
    assert "deva" not in keys
    assert len(keys) == 20


def test_top_products_by_revenue_and_units(get):
    by_revenue = get("/charts/top-products", months=18, metric="revenue", limit=5)["rows"]
    assert len(by_revenue) == 5
    assert by_revenue[0]["name"] == "Cremă hidratantă Novaderm 50ml"
    assert round(by_revenue[0]["revenue"]) == 5_426_694

    by_units = get("/charts/top-products", months=18, metric="units", limit=5)["rows"]
    assert [r["units"] for r in by_units] == sorted((r["units"] for r in by_units), reverse=True)


def test_top_products_respect_the_category_filter(get):
    rows = get("/charts/top-products", months=18, category="igiena", limit=20)["rows"]
    assert rows
    assert {row["category"] for row in rows} == {"Igienă"}


def test_unknown_category_is_rejected(client):
    assert client.get("/api/charts/categories", params={"category": "jucarii"}).status_code == 404
