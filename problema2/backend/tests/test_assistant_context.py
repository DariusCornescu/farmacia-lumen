"""The assistant's context: every page builds, stays small, and matches what the page shows."""

import json

import pytest

from app.db import connect
from app.domain.periods import resolve_period
from app.domain.scope import resolve_scope
from app.repositories.stores import load_stores
from app.services.assistant.context import (
    MAX_CONTEXT_CHARS,
    PAGES,
    SECTIONS,
    STOCK_ROWS_SENT,
    PageView,
    build_context,
)

VIEWS = [(page, None) for page in PAGES if page != "analize"] + [("analize", s) for s in SECTIONS]


@pytest.fixture(scope="module")
def conn():
    connection = connect()
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def network(conn):
    return load_stores(conn)


@pytest.mark.parametrize("months", [3, 18])
@pytest.mark.parametrize("county, store", [(None, None), ("cluj", None), (None, "cluj-marasti")])
@pytest.mark.parametrize("page, section", VIEWS)
def test_every_page_builds_small_json(conn, network, page, section, county, store, months):
    view = PageView(page, section, resolve_scope(network, county, store), resolve_period(months))
    text = build_context(conn, view, network)
    assert json.loads(text)
    assert len(text) < MAX_CONTEXT_CHARS


def test_map_context_has_the_kpis_the_page_shows(conn, network, get):

    view = PageView("harta", None, resolve_scope(network, None, None), resolve_period(6))
    context = json.loads(build_context(conn, view, network))
    assert context["rezumat"]["kpis"]["revenue"] == get("/summary", months=6)["kpis"]["revenue"]


def test_customers_context_falls_back_from_store_to_county(conn, network):

    view = PageView("clienti", None, resolve_scope(network, None, "cluj-marasti"), resolve_period(6))
    context = json.loads(build_context(conn, view, network))
    assert context["rezumat_clienti"]["county"]["slug"] == "cluj"


def test_customers_context_has_the_activity_cards(conn, network, get):
    """Inactive members, card use and enrolments, as the page shows them, are in the figures."""
    view = PageView("clienti", None, resolve_scope(network, "bihor", None), resolve_period(6))
    context = json.loads(build_context(conn, view, network))
    assert context["membri_inactivi"]["inactive"] == get("/customers/inactive", county="bihor")["inactive"]
    assert {"bonuri_cu_card", "inscrieri"} <= context.keys()


@pytest.mark.parametrize("page, section", [("grafice", None), ("analize", "produse")])
def test_product_pages_carry_the_product_extremes(conn, network, page, section):
    """Where people ask about products, the ends of the product rankings come along."""
    view = PageView(page, section, resolve_scope(network, "bihor", None), resolve_period(6))
    extremes = json.loads(build_context(conn, view, network))["extreme_produse"]
    assert extremes["high_margin_low_sales"]
    assert len(extremes["highest_margin"]) == extremes["per_list"]


def test_stock_list_is_shortened_and_says_so(conn, network):
    """Only the most urgent rows go in, with a note on how many there are in all."""
    view = PageView("analize", "stoc", resolve_scope(network, None, None), resolve_period(6))
    problems = json.loads(build_context(conn, view, network))["produse_cu_probleme"]
    assert len(problems["rows"]) == STOCK_ROWS_SENT
    assert f"din {problems['total_rows']}" in problems["rows_shown"]


def test_price_bands_keep_their_counts(conn, network):
    """Each price band is sent as its product count and a couple of examples, not the full list."""
    view = PageView("analize", "produse", resolve_scope(network, None, None), resolve_period(6))
    prices = json.loads(build_context(conn, view, network))["produse"]["prices"]
    for category in prices:
        assert sum(band["products"] for band in category["bands"]) == category["products"]


def test_unknown_page_or_section_is_refused(conn, network):
    scope, period = resolve_scope(network, None, None), resolve_period(6)
    with pytest.raises(ValueError):
        build_context(conn, PageView("admin", None, scope, period), network)
    with pytest.raises(ValueError):
        build_context(conn, PageView("analize", "salarii", scope, period), network)


def test_active_page_filters_and_extra_series_flow_into_context(conn, network):
    from app.repositories.products import find_category

    scope, period = resolve_scope(network, None, None), resolve_period(6)

    map_profit = json.loads(
        build_context(conn, PageView("harta", None, scope, period, measure="profit"), network)
    )
    assert map_profit["rezumat"]["measure"] == "profit"

    supplements = find_category(conn, "suplimente")
    charts_filtered = json.loads(
        build_context(conn, PageView("grafice", None, scope, period, category=supplements), network)
    )
    assert charts_filtered["venit_pe_luni"]["category"]["slug"] == "suplimente"
    assert {"bonuri_pe_luni", "unitati_pe_luni"} <= charts_filtered.keys()

    overstock = json.loads(
        build_context(conn, PageView("analize", "stoc", scope, period, statuses=("mult",)), network)
    )
    assert overstock["produse_cu_probleme"]["statuses"] == ["mult"]
    assert all(row["status"] == "mult" for row in overstock["produse_cu_probleme"]["rows"])

    customers_country = json.loads(build_context(conn, PageView("clienti", None, scope, period), network))
    assert "varste_pe_judete" in customers_country
