"""Response models. Every number the dashboard shows is computed here on the server."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Measure = Literal["revenue", "profit", "target"]
Metric = Literal["revenue", "units"]
TargetStatus = Literal["met", "near", "below", "no_data"]
StoreStatus = Literal["open", "new", "closed"]
Level = Literal["country", "county", "store"]


# ---------- shared ----------


class PeriodInfo(BaseModel):
    length: int
    months: list[str]
    comparison_months: list[str] | None


class NamedRef(BaseModel):
    slug: str
    name: str


class ScopeInfo(BaseModel):
    level: Level
    county: NamedRef | None
    store: NamedRef | None


class ComparisonInfo(BaseModel):
    """How the change versus last year was computed."""

    available: bool
    # 'full_range': the 18-month period has no earlier year; 'no_history': no store was open in both years.
    reason: Literal["ok", "full_range", "no_history"]
    comparable_stores: int
    total_stores: int


class MetricKpi(BaseModel):
    value: float
    delta_pct: float | None


class ProfitKpi(BaseModel):
    value: float
    margin_pct: float | None
    delta_pct: float | None


class TargetKpi(BaseModel):
    attainment_pct: float | None
    status: TargetStatus
    revenue: float
    target: float


class Kpis(BaseModel):
    revenue: MetricKpi
    profit: ProfitKpi
    target: TargetKpi
    receipts: MetricKpi
    comparison: ComparisonInfo


# ---------- meta ----------


class CountyMeta(BaseModel):
    slug: str
    name: str
    store_count: int


class StoreMeta(BaseModel):
    slug: str
    name: str
    city: str
    county_slug: str
    status: StoreStatus


class Meta(BaseModel):
    data_start: str
    data_end: str
    months: list[str]
    periods: list[PeriodInfo]
    default_period: int
    counties: list[CountyMeta]
    stores: list[StoreMeta]
    categories: list[NamedRef]


# ---------- map ----------


class MapCounty(BaseModel):
    slug: str
    name: str
    store_count: int
    value: float | None
    # 1 (lowest) to 5 (highest) for revenue and profit; None for the target measure or without data.
    bucket: int | None
    target_status: TargetStatus | None


class LegendStep(BaseModel):
    bucket: int
    min: float
    max: float


class MapStore(BaseModel):
    slug: str
    name: str
    city: str
    county_slug: str
    lat: float | None
    lon: float | None
    status: StoreStatus
    closed_on: str | None
    revenue: float
    target_pct: float | None
    target_status: TargetStatus
    # Revenue for each of the 18 months; None for months the store was not open.
    sparkline: list[float | None]


class MapResponse(BaseModel):
    period: PeriodInfo
    measure: Measure
    counties: list[MapCounty]
    legend: list[LegendStep]
    stores: list[MapStore]
    sparkline_months: list[str]


# ---------- summary ----------


class CountyRank(BaseModel):
    slug: str
    name: str
    value: float | None
    # Bar length relative to the largest value in the list, 0-100.
    bar_pct: float
    target_status: TargetStatus


class StoreRow(BaseModel):
    slug: str
    name: str
    status: StoreStatus
    revenue: float
    target_pct: float | None
    target_status: TargetStatus
    sparkline: list[float | None]


class StoreLabel(BaseModel):
    kind: Literal["open_since", "opened_recently", "closed"]
    date: str


class StoreProfile(BaseModel):
    name: str
    city: str
    county: NamedRef
    address: str | None
    label: StoreLabel
    sqm: int | None
    staff: int | None
    card_receipt_share_pct: float | None


class SummaryResponse(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    measure: Measure
    kpis: Kpis
    counties: list[CountyRank] | None  # country level
    card_members: int | None  # county level
    stores: list[StoreRow] | None  # county level
    store: StoreProfile | None  # store level
    sparkline_months: list[str]


# ---------- charts ----------


class MonthValue(BaseModel):
    month: str
    value: float | None


class RevenueMonth(BaseModel):
    month: str
    revenue: float
    target: float | None


class CategoryShare(BaseModel):
    slug: str
    name: str
    revenue: float
    units: int
    share_pct: float | None


class AttainmentRow(BaseModel):
    key: str  # store slug or month
    label: str
    attainment_pct: float | None
    status: TargetStatus
    revenue: float
    target: float


class AttainmentResponse(BaseModel):
    mode: Literal["by_store", "by_month"]
    rows: list[AttainmentRow]


class ProductRow(BaseModel):
    id: int
    name: str
    category: str
    revenue: float
    units: int


class ChartSeries(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    category: NamedRef | None
    points: list[MonthValue]


class RevenueSeries(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    category: NamedRef | None
    points: list[RevenueMonth]


class CategoryBreakdown(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    category: NamedRef | None
    metric: Metric
    # Main categories, or the subcategories of `category` when one is selected.
    level: Literal["category", "subcategory"]
    rows: list[CategoryShare]


class TopProducts(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    category: NamedRef | None
    metric: Metric
    rows: list[ProductRow]


class AttainmentChart(AttainmentResponse):
    scope: ScopeInfo
    period: PeriodInfo


# ---------- customers ----------


class CustomerSummary(BaseModel):
    county: NamedRef | None
    period: PeriodInfo
    members: int
    never_bought: int
    card_receipt_share_pct: float | None
    unknown_age: int


class AgeGroupRow(BaseModel):
    label: str
    members: int
    pct_of_known: float | None
    pct_of_all: float | None


class AgeGroups(BaseModel):
    county: NamedRef | None
    members: int
    known: int
    groups: list[AgeGroupRow]
    unknown: AgeGroupRow


class AgeMixRow(BaseModel):
    group: str
    revenue: float
    # Share of the group's spend per category, in the order of `categories`.
    shares: list[float | None]


class AgeMixInsight(BaseModel):
    """The category whose share differs most between age groups."""

    category: NamedRef
    highest_group: str
    highest_pct: float
    lowest_group: str
    lowest_pct: float
    spread_pp: float


class AgeCategoryMix(BaseModel):
    county: NamedRef | None
    period: PeriodInfo
    categories: list[NamedRef]
    rows: list[AgeMixRow]
    insight: AgeMixInsight | None


class CountyAgeRow(BaseModel):
    slug: str
    name: str
    members: int
    unknown: int
    # Share of members with a known age per group, in the order of `groups`.
    shares: list[float | None]
    # Percentage points above (+) or below (-) the network share, per group.
    diff_pp: list[float | None]


class AgeByCounty(BaseModel):
    groups: list[str]
    # Share of all members with a known age per group, the reference for `diff_pp`.
    network_shares: list[float | None]
    rows: list[CountyAgeRow]


# --- Analyses: stock ---

StockStatus = Literal["lipsa", "putin", "bine", "mult"]


class StockStatusCounts(BaseModel):
    lipsa: int
    putin: int
    bine: int
    mult: int


class StockStoreRow(BaseModel):
    store: NamedRef
    store_status: StoreStatus
    # Stock at the end of the data; None for a closed store, which has no stock left.
    counts: StockStatusCounts | None
    median_cover_days: float | None
    # Days a product opened with no stock and sold nothing, summed over products, in the period.
    out_of_stock_days: int
    out_of_stock_pct: float | None


class StockStores(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    as_of: str
    safety_days: int
    total: StockStoreRow
    rows: list[StockStoreRow]


class StockProductRow(BaseModel):
    store: NamedRef
    product: str
    subcategory: str
    stock: int
    per_day: float
    cover_days: float | None
    out_of_stock_days: int
    season_index: float
    demand_per_day: float
    cycle_days: float
    cycle_is_store_median: bool
    recommended: int
    status: StockStatus


class StockProducts(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    category: NamedRef | None
    as_of: str
    # Month the seasonal index looks ahead to, 'YYYY-MM'.
    season_month: str
    safety_days: int
    counts: StockStatusCounts
    statuses: list[StockStatus]
    page: int
    pages: int
    page_size: int
    total_rows: int
    rows: list[StockProductRow]


# --- Analyses: stores ---


class StoreProductivityRow(BaseModel):
    store: NamedRef
    store_status: StoreStatus
    sqm: int | None
    staff: int | None
    # Months the store was open in the period (calendar days / 30.4375); 0 when closed all period.
    active_months: float
    revenue: float
    revenue_per_month: float | None
    per_sqm: float | None
    per_staff: float | None
    # Place among the network stores open in the period, 1 = highest.
    rank_sqm: int | None
    rank_staff: int | None


class StoreProductivity(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    network_median_per_sqm: float | None
    network_median_per_staff: float | None
    ranked_stores: int
    rows: list[StoreProductivityRow]


# --- Analyses: products ---


class PriceBand(BaseModel):
    label: str
    low: float
    # None for the open-ended top band.
    high: float | None


class PricedProduct(BaseModel):
    name: str
    price: float


class CategoryPrices(BaseModel):
    category: NamedRef
    # Products per price band, cheapest first, in the order of `bands`.
    bands: list[list[PricedProduct]]
    products: int
    min_price: float
    median_price: float
    max_price: float
    median_change_pct: float | None


class CategoryProfit(BaseModel):
    category: NamedRef
    revenue: float
    profit: float
    margin_pct: float | None


class CategoryMarginSeries(BaseModel):
    category: NamedRef
    # Margin per month in the order of `months`; None in a month without sales.
    values: list[float | None]


class ProductsAnalysis(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    # Shelf prices are the same in every store: in force on `prices_as_of`,
    # compared with `prices_compared_with`.
    prices_as_of: str
    prices_compared_with: str
    bands: list[PriceBand]
    prices: list[CategoryPrices]
    profit: list[CategoryProfit]
    months: list[str]
    margin: list[CategoryMarginSeries]


# --- Analyses: basket ---


class ReceiptSizesInfo(BaseModel):
    # Receipts with at least one sale line; receipts holding only returns are left out.
    receipts: int
    single: int
    single_pct: float | None
    avg_value: float
    avg_single: float
    avg_multi: float


class SubcategoryAloneRow(BaseModel):
    subcategory: str
    receipts: int
    single_receipts: int
    # Share of the receipts holding the subcategory where it is the only line.
    alone_pct: float | None


class ProductPairRow(BaseModel):
    a: str
    b: str
    together: int
    expected: float
    lift: float


class BasketAnalysis(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    receipts: ReceiptSizesInfo
    subcategories: list[SubcategoryAloneRow]
    # Pairs are always counted on the whole network.
    pairs_scope: Literal["country"]
    pair_baskets: int
    pair_min_together: int
    pairs: list[ProductPairRow]


# --- Analyses: season ---


class EventUplift(BaseModel):
    name: str
    date: str
    kind: str
    # Ordinary days the event is compared with.
    baseline_days: int
    # Campaigns running during the four weeks around the event.
    offers: list[str]
    # Sales against ordinary days, in percent, in the order of `columns`.
    before: list[float | None]
    after: list[float | None]


class CategoryRevenueSeries(BaseModel):
    category: NamedRef
    values: list[float | None]


class SeasonMarker(BaseModel):
    month: str
    name: str


class SeasonAnalysis(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    window_days: int
    # 'total' first, then the main categories by name.
    columns: list[str]
    events: list[EventUplift]
    months: list[str]
    revenue: list[CategoryRevenueSeries]
    markers: list[SeasonMarker]


# --- Analyses: promotions ---


class MeasureChange(BaseModel):
    actual: float
    # What the same days would have brought in ordinary weeks.
    expected: float
    change_pct: float | None


class CampaignResult(BaseModel):
    name: str
    kind: str
    value: float
    start: str
    end: str
    products: int
    # Ordinary days the campaign is compared with.
    baseline_days: int
    units: MeasureChange
    revenue: MeasureChange
    profit: MeasureChange
    margin_pct: float | None
    usual_margin_pct: float | None


class PromotionsAnalysis(BaseModel):
    scope: ScopeInfo
    period: PeriodInfo
    baseline_weeks: int
    campaigns: list[CampaignResult]


# --- Customers: inactive members, card use, enrolments ---


class InactiveGroup(BaseModel):
    label: str
    inactive: int
    members: int
    inactive_pct: float | None
    # Set for a county whose stores have all closed: its members had nowhere left to buy.
    note: str | None = None


class InactiveMembers(BaseModel):
    county: NamedRef | None
    as_of: str
    # Members whose last purchase is before this day are inactive.
    cutoff: str
    inactive_days: int
    members_with_purchase: int
    never_bought: int
    inactive: int
    inactive_pct: float | None
    inactive_one_visit: int
    # The share without the counties whose stores have all closed; None when there is no such county.
    inactive_pct_open_counties: float | None
    closed_counties: list[str]
    by_age: list[InactiveGroup]
    # Empty for a single county.
    by_county: list[InactiveGroup]


class CardMonthShare(BaseModel):
    month: str
    receipts_pct: float | None
    revenue_pct: float | None


class CardStoreShare(BaseModel):
    store: NamedRef
    receipts: int
    receipts_pct: float | None


class CardSplit(BaseModel):
    county: NamedRef | None
    period: PeriodInfo
    receipts_pct: float | None
    revenue_pct: float | None
    basket_card: float | None
    basket_without: float | None
    monthly: list[CardMonthShare]
    by_store: list[CardStoreShare]


class Enrollments(BaseModel):
    county: NamedRef | None
    period: PeriodInfo
    months: list[str]
    values: list[int]
    total: int
    # Same months a year earlier; None for 18 months where shifting by a year would overlap.
    previous_total: int | None
    change_pct: float | None


# -------------- assistant -----------------
AssistantPage = Literal["harta", "grafice", "clienti", "analize"]
AssistantSection = Literal["stoc", "promotii", "sezon", "cos", "produse", "farmacii"]


class AssistantTurn(BaseModel):
    """An earlier question and its answer, as the browser remembers them. Untrusted, like the question."""

    page: AssistantPage
    section: AssistantSection | None = None
    question: str = Field(min_length=1, max_length=500)
    # The guard cuts answers to 1 200 characters and may add " …".
    answer: str = Field(min_length=1, max_length=1_210)

    @model_validator(mode="after")
    def validate_page_section(self) -> "AssistantTurn":
        if (self.page == "analize") != (self.section is not None):
            raise ValueError("section goes with the 'analize' page and only with it")
        return self


class AssistantQuestion(BaseModel):
    page: AssistantPage
    section: AssistantSection | None = None
    county: str | None = Field(default=None, max_length=60)
    store: str | None = Field(default=None, max_length=60)
    months: int
    measure: Measure | None = None
    category: str | None = Field(default=None, max_length=60)
    statuses: list[StockStatus] | None = None
    question: str = Field(min_length=3, max_length=500)
    # The last few exchanges, oldest first, so a follow-up such as "try again" can be understood.
    history: list[AssistantTurn] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def validate_cleaned_question(self) -> "AssistantQuestion":
        cleaned = " ".join(self.question.replace("<", " ").replace(">", " ").split())
        if len(cleaned) < 3:
            raise ValueError("question must contain at least 3 usable characters")
        return self


class AssistantAnswer(BaseModel):
    answer: str


class ProductFigures(BaseModel):
    name: str
    category: str
    revenue: float
    units: int
    profit: float
    # Profit over net revenue, in percent; None when net revenue is zero or negative.
    margin_pct: float | None


class ProductExtremes(BaseModel):
    """The ends of the product rankings at a scope and period, for the assistant only.

    Aggregates per product: no receipts, no customers. Each list holds a few products, so the
    figures stay small while questions such as "best margin but weakest sales" can be answered.
    Scope and period are those of the page it is sent with, so they are not repeated here.
    """

    # Products in the catalog, and how many of them sold at least once here.
    catalog_products: int
    products_sold: int
    per_list: int
    # Products whose net revenue is zero or less (returns) are left out of the margin lists.
    highest_margin: list[ProductFigures]
    lowest_margin: list[ProductFigures]
    best_sellers: list[ProductFigures]
    weakest_sellers: list[ProductFigures]
    # Margin at or above the median, revenue in the bottom quarter; highest margin first.
    high_margin_low_sales: list[ProductFigures]
    # A few catalog products with no sale at all here.
    not_sold: list[str]
