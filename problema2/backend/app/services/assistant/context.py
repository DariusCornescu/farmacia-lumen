"""
The figures the assistant may use, collected from the same services the pages call
The model never queries the actual database
"""

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from app.domain.periods import Period
from app.domain.scope import Scope, Store, resolve_scope
from app.repositories.products import Category
from app.schemas import Measure
from app.services import charts as charts_service
from app.services import customer_activity
from app.services import customers as customer_service
from app.services import map as map_service
from app.services.analyses import basket, products, promotions, season, stock
from app.services.analyses import stores as store_analysis
from app.services.assistant.extremes import product_extremes

PAGES = ("harta", "grafice", "clienti", "analize")
SECTIONS = ("stoc", "promotii", "sezon", "cos", "produse", "farmacii")

# Input cap: about 4 500 tokens of figures. Every page fits under it (tests/test_assistant_context.py);
# the largest are Grafice and Clienți (country level with county age mix).
MAX_CONTEXT_CHARS = 15_000
# The stock page's problem list, most urgent first, and example products per price band.
STOCK_ROWS_SENT = 10
PRICE_EXAMPLES_PER_BAND = 2
DEFAULT_STOCK_STATUSES = ("lipsa", "putin")


class ContextTooLarge(ValueError):
    """A page's figures are longer than the input cap."""


@dataclass(frozen=True)
class PageView:
    """What the person is looking at"""

    page: str
    section: str | None
    scope: Scope
    period: Period
    measure: Measure = "revenue"
    category: Category | None = None
    statuses: tuple[str, ...] = DEFAULT_STOCK_STATUSES


Builder = Callable[[sqlite3.Connection, PageView, list[Store]], dict[str, BaseModel]]


def map_page(connection: sqlite3.Connection, view: PageView, network: list[Store]) -> dict[str, BaseModel]:

    return {"rezumat": map_service.build_summary(connection, view.scope, view.period, view.measure)}


def charts_page(connection: sqlite3.Connection, view: PageView, network: list[Store]) -> dict[str, BaseModel]:

    scope, period, category = view.scope, view.period, view.category
    return {
        "venit_pe_luni": charts_service.revenue_monthly(connection, scope, period, category),
        "marja_pe_luni": charts_service.monthly_series(connection, scope, period, category, "margin"),
        "bonuri_pe_luni": charts_service.monthly_series(connection, scope, period, category, "receipts"),
        "bon_mediu_pe_luni": charts_service.monthly_series(connection, scope, period, category, "basket"),
        "unitati_pe_luni": charts_service.monthly_series(connection, scope, period, category, "units"),
        "categorii": charts_service.category_breakdown(connection, scope, period, category, "revenue"),
        "realizare_target": charts_service.target_attainment(connection, scope, period),
        "top_produse": charts_service.top_products(connection, scope, period, category, "revenue", 10),
        "extreme_produse": product_extremes(connection, scope, period),
    }


def customers_page(
    connection: sqlite3.Connection, view: PageView, network: list[Store]
) -> dict[str, BaseModel]:

    scope = resolve_scope(network, view.scope.county_slug, None)
    parts: dict[str, BaseModel] = {
        "rezumat_clienti": customer_service.customer_summary(connection, scope, view.period),
        "grupe_de_varsta": customer_service.age_groups(connection, scope),
        "categorii_pe_varsta": customer_service.age_category_mix(connection, scope, view.period),
        # The activity cards under the age tables: inactive members, card use, new members.
        "membri_inactivi": customer_activity.inactive_members(connection, scope, network),
        "bonuri_cu_card": customer_activity.card_split(connection, scope, view.period),
        "inscrieri": customer_activity.enrollments(connection, scope, view.period),
    }
    if scope.level == "country":
        parts["varste_pe_judete"] = customer_service.age_by_county(connection, tuple(network))
    return parts


def analyses_page(
    connection: sqlite3.Connection, view: PageView, network: list[Store]
) -> dict[str, BaseModel]:

    scope, period = view.scope, view.period
    match view.section:
        case "stoc":
            return {
                "stoc_pe_farmacii": stock.stock_stores(connection, scope, period),
                "produse_cu_probleme": stock.stock_products(
                    connection, scope, period, view.category, view.statuses, 1
                ),
            }
        case "promotii":
            return {"campanii": promotions.promotions_analysis(connection, scope, period)}
        case "sezon":
            return {"sezon": season.season_analysis(connection, scope, period)}
        case "cos":
            return {"cos": basket.basket_analysis(connection, scope, period)}
        case "produse":
            return {
                "produse": products.products_analysis(connection, scope, period),
                "extreme_produse": product_extremes(connection, scope, period),
            }
        case "farmacii":
            return {"farmacii": store_analysis.store_productivity(connection, scope, network, period)}

    raise ValueError(f"unknown analyses section {view.section!r}")


BUILDERS: dict[str, Builder] = {
    "harta": map_page,
    "grafice": charts_page,
    "clienti": customers_page,
    "analize": analyses_page,
}


def shorten(data: dict) -> dict:
    """Cut the two long lists down. The totals that describe them stay whole, and the model is
    told how much of the list it sees, so it does not take a shortened list for the whole one."""
    problems = data.get("produse_cu_probleme")
    if problems and len(problems.get("rows", [])) > STOCK_ROWS_SENT:
        problems["rows"] = problems["rows"][:STOCK_ROWS_SENT]
        problems["rows_shown"] = f"primele {STOCK_ROWS_SENT} din {problems['total_rows']}, cele mai urgente"
    products = data.get("produse")
    if products:
        for category in products.get("prices", []):
            category["bands"] = [
                {"products": len(band), "examples": band[:PRICE_EXAMPLES_PER_BAND]}
                for band in category["bands"]
            ]
    return data


def build_context(connection: sqlite3.Connection, view: PageView, network: list[Store]) -> str:
    """The page's figures as compact JSON, at most MAX_CONTEXT_CHARS long."""
    if view.page not in BUILDERS:
        raise ValueError(f"unknown page {view.page!r}")

    parts = BUILDERS[view.page](connection, view, network)
    data = {name: model.model_dump(mode="json", exclude_none=True) for name, model in parts.items()}
    text = json.dumps(shorten(data), ensure_ascii=False, separators=(",", ":"))
    if len(text) > MAX_CONTEXT_CHARS:
        # A page grew past the cap: refuse rather than send a prompt nobody budgeted for.
        raise ContextTooLarge(f"{view.page}/{view.section}: {len(text)} chars, cap {MAX_CONTEXT_CHARS}")
    return text
