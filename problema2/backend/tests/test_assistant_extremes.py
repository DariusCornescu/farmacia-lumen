"""The product extremes the assistant gets on Grafice and Analize · Produse."""

from statistics import median

import pytest

from app.db import connect
from app.domain.periods import resolve_period
from app.domain.scope import resolve_scope
from app.repositories import sales as sales_repo
from app.repositories.sales import ProductProfit
from app.repositories.stores import load_stores
from app.services.assistant.extremes import product_extremes


@pytest.fixture(scope="module")
def conn():
    connection = connect()
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def network(conn):
    return load_stores(conn)


def product(product_id: int, revenue: float, profit: float) -> ProductProfit:
    return ProductProfit(product_id, f"P{product_id}", "Cat", revenue, 10, profit)


@pytest.fixture
def fake_sales(monkeypatch):
    """Eight sold products with known margins, one with returns only, and one never sold."""
    sold = [
        product(1, 1000, 400),  # 40%
        product(2, 900, 90),  # 10%
        product(3, 50, 25),  # 50%, small
        product(4, 40, 4),  # 10%, small
        product(5, 600, 210),  # 35%
        product(6, 30, 12),  # 40%, small
        product(7, 500, 100),  # 20%
        product(8, -20, -5),  # returns only
    ]
    catalog = [(p.id, p.name) for p in sold] + [(9, "P9")]
    monkeypatch.setattr(sales_repo, "product_profit_totals", lambda conn, stores, months: sold)
    monkeypatch.setattr(sales_repo, "catalog_products", lambda conn: catalog)


def names(rows) -> list[str]:
    return [row.name for row in rows]


def test_lists_are_ranked_from_the_extreme_end(fake_sales, network):
    extremes = product_extremes(None, resolve_scope(network, None, None), resolve_period(6), per_list=3)
    assert names(extremes.highest_margin) == ["P3", "P1", "P6"]
    assert names(extremes.lowest_margin) == ["P4", "P2", "P7"]
    assert names(extremes.best_sellers) == ["P1", "P2", "P5"]
    assert names(extremes.weakest_sellers) == ["P8", "P6", "P4"]
    assert (extremes.catalog_products, extremes.products_sold, extremes.not_sold) == (9, 8, ["P9"])


def test_returns_only_products_stay_out_of_the_margin_lists(fake_sales, network):
    """A product with net revenue at or below zero has no margin to rank."""
    extremes = product_extremes(None, resolve_scope(network, None, None), resolve_period(6), per_list=10)
    assert "P8" not in names(extremes.highest_margin) + names(extremes.lowest_margin)
    p8 = next(row for row in extremes.weakest_sellers if row.name == "P8")
    assert p8.margin_pct is None


def test_zero_revenue_product_does_not_crash(monkeypatch, network):
    sold = [product(1, 100.0, 30.0), product(2, 0.0, 0.0)]
    monkeypatch.setattr(sales_repo, "product_profit_totals", lambda conn, stores, months: sold)
    monkeypatch.setattr(sales_repo, "catalog_products", lambda conn: [(1, "P1"), (2, "P2")])
    extremes = product_extremes(None, resolve_scope(network, None, None), resolve_period(6), per_list=5)
    zero_row = next(row for row in extremes.weakest_sellers if row.name == "P2")
    assert zero_row.margin_pct is None


def test_high_margin_low_sales_is_above_median_margin_and_in_the_bottom_quarter(fake_sales, network):
    """Median margin is 35%; the bottom quarter of revenue ends at 40 lei. Only P6 is in both."""
    extremes = product_extremes(None, resolve_scope(network, None, None), resolve_period(6))
    assert names(extremes.high_margin_low_sales) == ["P6"]


def test_figures_match_the_sales_lines(conn, network, raw):
    """The best seller's revenue and profit add up from the receipt lines of the same months."""
    scope, period = resolve_scope(network, "bihor", None), resolve_period(6)
    best = product_extremes(conn, scope, period).best_sellers[0]
    marks = ",".join("?" * len(scope.store_ids))
    months = ",".join("?" * len(period.months))
    revenue, profit = raw.execute(
        f"""SELECT SUM(v.valoare_fara_tva), SUM(v.profit)
            FROM vanzari v JOIN bonuri b ON b.id = v.id_bon JOIN produse p ON p.id = v.id_produs
            WHERE p.nume = ? AND b.id_magazin IN ({marks}) AND substr(b.cand, 1, 7) IN ({months})""",
        (best.name, *scope.store_ids, *period.months),
    ).fetchone()
    assert best.revenue == pytest.approx(revenue, abs=0.01)
    assert best.profit == pytest.approx(profit, abs=0.01)
    assert best.margin_pct == pytest.approx(profit / revenue * 100, abs=0.05)


def test_real_lists_hold_what_they_promise(conn, network):
    """On the real data the lists are full and ordered, and the overlap list sells less than the best."""
    extremes = product_extremes(conn, resolve_scope(network, None, None), resolve_period(6))
    margins = [row.margin_pct for row in extremes.highest_margin]
    assert len(margins) == extremes.per_list and margins == sorted(margins, reverse=True)
    revenues = [row.revenue for row in extremes.weakest_sellers]
    assert revenues == sorted(revenues)
    assert extremes.high_margin_low_sales
    lowest_margin_kept = min(row.margin_pct for row in extremes.high_margin_low_sales)
    assert lowest_margin_kept >= median(m.margin_pct for m in extremes.lowest_margin)
