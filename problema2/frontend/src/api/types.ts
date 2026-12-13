/** Shapes of the API responses (see backend/app/schemas.py). */

export type Measure = "revenue" | "profit" | "target";
export type TargetStatus = "met" | "near" | "below" | "no_data";
export type StoreStatus = "open" | "new" | "closed";
export type Level = "country" | "county" | "store";

export interface NamedRef {
  slug: string;
  name: string;
}

export interface PeriodInfo {
  length: number;
  months: string[];
  comparison_months: string[] | null;
}

export interface CountyMeta extends NamedRef {
  store_count: number;
}

export interface StoreMeta extends NamedRef {
  city: string;
  county_slug: string;
  status: StoreStatus;
}

export interface Meta {
  data_start: string;
  data_end: string;
  months: string[];
  periods: PeriodInfo[];
  default_period: number;
  counties: CountyMeta[];
  stores: StoreMeta[];
  categories: NamedRef[];
}

export interface ScopeInfo {
  level: Level;
  county: NamedRef | null;
  store: NamedRef | null;
}

export interface ComparisonInfo {
  available: boolean;
  reason: "ok" | "full_range" | "no_history";
  comparable_stores: number;
  total_stores: number;
}

export interface Kpis {
  revenue: { value: number; delta_pct: number | null };
  profit: { value: number; margin_pct: number | null; delta_pct: number | null };
  target: { attainment_pct: number | null; status: TargetStatus; revenue: number; target: number };
  receipts: { value: number; delta_pct: number | null };
  comparison: ComparisonInfo;
}

export interface CountyRank extends NamedRef {
  value: number | null;
  /** Bar length relative to the largest value in the list, 0-100. */
  bar_pct: number;
  target_status: TargetStatus;
}

export interface StoreRow extends NamedRef {
  status: StoreStatus;
  revenue: number;
  target_pct: number | null;
  target_status: TargetStatus;
  sparkline: (number | null)[];
}

export interface StoreProfile {
  name: string;
  city: string;
  county: NamedRef;
  address: string | null;
  label: { kind: "open_since" | "opened_recently" | "closed"; date: string };
  sqm: number | null;
  staff: number | null;
  card_receipt_share_pct: number | null;
}

export interface SummaryResponse {
  scope: ScopeInfo;
  period: PeriodInfo;
  measure: Measure;
  kpis: Kpis;
  counties: CountyRank[] | null;
  card_members: number | null;
  stores: StoreRow[] | null;
  store: StoreProfile | null;
  sparkline_months: string[];
}

export interface MapCounty extends NamedRef {
  store_count: number;
  value: number | null;
  /** 1 (lowest) to 5 (highest) for revenue and profit; null for the target measure or without data. */
  bucket: number | null;
  target_status: TargetStatus | null;
}

export interface LegendStep {
  bucket: number;
  min: number;
  max: number;
}

export interface MapStore extends NamedRef {
  city: string;
  county_slug: string;
  lat: number | null;
  lon: number | null;
  status: StoreStatus;
  closed_on: string | null;
  revenue: number;
  target_pct: number | null;
  target_status: TargetStatus;
  sparkline: (number | null)[];
}

export interface MapResponse {
  period: PeriodInfo;
  measure: Measure;
  counties: MapCounty[];
  legend: LegendStep[];
  stores: MapStore[];
  sparkline_months: string[];
}

export type Metric = "revenue" | "units";

/** Fields every chart response carries. */
export interface ChartEnvelope {
  scope: ScopeInfo;
  period: PeriodInfo;
  category: NamedRef | null;
}

export interface MonthValue {
  month: string;
  value: number | null;
}

export interface ChartSeries extends ChartEnvelope {
  points: MonthValue[];
}

export interface RevenueMonth {
  month: string;
  revenue: number;
  target: number | null;
}

export interface RevenueSeries extends ChartEnvelope {
  points: RevenueMonth[];
}

export interface CategoryShare extends NamedRef {
  revenue: number;
  units: number;
  share_pct: number | null;
}

export interface CategoryBreakdown extends ChartEnvelope {
  metric: Metric;
  /** Main categories, or the subcategories of the selected category. */
  level: "category" | "subcategory";
  rows: CategoryShare[];
}

export interface AttainmentRow {
  /** Store slug or month. */
  key: string;
  label: string;
  attainment_pct: number | null;
  status: TargetStatus;
  revenue: number;
  target: number;
}

export interface AttainmentChart {
  mode: "by_store" | "by_month";
  rows: AttainmentRow[];
  scope: ScopeInfo;
  period: PeriodInfo;
}

export interface ProductRow {
  id: number;
  name: string;
  category: string;
  revenue: number;
  units: number;
}

export interface TopProducts extends ChartEnvelope {
  metric: Metric;
  rows: ProductRow[];
}

export interface CustomerSummary {
  county: NamedRef | null;
  period: PeriodInfo;
  members: number;
  never_bought: number;
  card_receipt_share_pct: number | null;
  unknown_age: number;
}

export interface AgeGroupRow {
  label: string;
  members: number;
  pct_of_known: number | null;
  pct_of_all: number | null;
}

export interface AgeGroups {
  county: NamedRef | null;
  members: number;
  known: number;
  groups: AgeGroupRow[];
  unknown: AgeGroupRow;
}

export interface AgeMixRow {
  group: string;
  revenue: number;
  /** Share of the group's spend per category, in the order of `categories`. */
  shares: (number | null)[];
}

export interface AgeMixInsight {
  category: NamedRef;
  highest_group: string;
  highest_pct: number;
  lowest_group: string;
  lowest_pct: number;
  spread_pp: number;
}

export interface AgeCategoryMix {
  county: NamedRef | null;
  period: PeriodInfo;
  categories: NamedRef[];
  rows: AgeMixRow[];
  insight: AgeMixInsight | null;
}

export interface CountyAgeRow extends NamedRef {
  members: number;
  unknown: number;
  /** Share of members with a known age per group, in the order of `groups`. */
  shares: (number | null)[];
  /** Percentage points above (+) or below (−) the network share, per group. */
  diff_pp: (number | null)[];
}

export interface AgeByCounty {
  groups: string[];
  /** Share of all members with a known age per group, the reference for `diff_pp`. */
  network_shares: (number | null)[];
  rows: CountyAgeRow[];
}

// --- Analyses: stock ---

export type StockStatus = "lipsa" | "putin" | "bine" | "mult";

export type StockStatusCounts = Record<StockStatus, number>;

export interface StockStoreRow {
  store: NamedRef;
  store_status: StoreStatus;
  /** Stock at the end of the data; null for a closed store. */
  counts: StockStatusCounts | null;
  median_cover_days: number | null;
  /** Days a product opened with no stock and sold nothing, summed over products, in the period. */
  out_of_stock_days: number;
  out_of_stock_pct: number | null;
}

export interface StockStores {
  scope: ScopeInfo;
  period: PeriodInfo;
  as_of: string;
  safety_days: number;
  total: StockStoreRow;
  rows: StockStoreRow[];
}

export interface StockProductRow {
  store: NamedRef;
  product: string;
  subcategory: string;
  stock: number;
  per_day: number;
  cover_days: number | null;
  out_of_stock_days: number;
  season_index: number;
  demand_per_day: number;
  cycle_days: number;
  cycle_is_store_median: boolean;
  recommended: number;
  status: StockStatus;
}

export interface StockProducts {
  scope: ScopeInfo;
  period: PeriodInfo;
  category: NamedRef | null;
  as_of: string;
  season_month: string;
  safety_days: number;
  counts: StockStatusCounts;
  statuses: StockStatus[];
  page: number;
  pages: number;
  page_size: number;
  total_rows: number;
  rows: StockProductRow[];
}

// --- Analyses: stores ---

export interface StoreProductivityRow {
  store: NamedRef;
  store_status: StoreStatus;
  sqm: number | null;
  staff: number | null;
  /** Months the store was open in the period; 0 when closed all period. */
  active_months: number;
  revenue: number;
  revenue_per_month: number | null;
  per_sqm: number | null;
  per_staff: number | null;
  /** Place among the network stores open in the period, 1 = highest. */
  rank_sqm: number | null;
  rank_staff: number | null;
}

export interface StoreProductivity {
  scope: ScopeInfo;
  period: PeriodInfo;
  network_median_per_sqm: number | null;
  network_median_per_staff: number | null;
  ranked_stores: number;
  rows: StoreProductivityRow[];
}

// --- Analyses: products ---

export interface PriceBand {
  label: string;
  low: number;
  /** null for the open-ended top band. */
  high: number | null;
}

export interface PricedProduct {
  name: string;
  price: number;
}

export interface CategoryPrices {
  category: NamedRef;
  /** Products per price band, cheapest first, in the order of `bands`. */
  bands: PricedProduct[][];
  products: number;
  min_price: number;
  median_price: number;
  max_price: number;
  median_change_pct: number | null;
}

export interface CategoryProfit {
  category: NamedRef;
  revenue: number;
  profit: number;
  margin_pct: number | null;
}

export interface CategoryMarginSeries {
  category: NamedRef;
  values: (number | null)[];
}

export interface ProductsAnalysis {
  scope: ScopeInfo;
  period: PeriodInfo;
  prices_as_of: string;
  prices_compared_with: string;
  bands: PriceBand[];
  prices: CategoryPrices[];
  profit: CategoryProfit[];
  months: string[];
  margin: CategoryMarginSeries[];
}

// --- Analyses: basket ---

export interface ReceiptSizesInfo {
  /** Receipts with at least one sale line; receipts holding only returns are left out. */
  receipts: number;
  single: number;
  single_pct: number | null;
  avg_value: number;
  avg_single: number;
  avg_multi: number;
}

export interface SubcategoryAloneRow {
  subcategory: string;
  receipts: number;
  single_receipts: number;
  /** Share of the receipts holding the subcategory where it is the only line. */
  alone_pct: number | null;
}

export interface ProductPairRow {
  a: string;
  b: string;
  together: number;
  expected: number;
  lift: number;
}

export interface BasketAnalysis {
  scope: ScopeInfo;
  period: PeriodInfo;
  receipts: ReceiptSizesInfo;
  subcategories: SubcategoryAloneRow[];
  /** Pairs are always counted on the whole network. */
  pairs_scope: "country";
  pair_baskets: number;
  pair_min_together: number;
  pairs: ProductPairRow[];
}

// --- Analyses: season ---

export interface EventUplift {
  name: string;
  date: string;
  kind: string;
  /** Ordinary days the event is compared with. */
  baseline_days: number;
  /** Campaigns running during the four weeks around the event. */
  offers: string[];
  /** Sales against ordinary days, in percent, in the order of `columns`. */
  before: (number | null)[];
  after: (number | null)[];
}

export interface CategoryRevenueSeries {
  category: NamedRef;
  values: (number | null)[];
}

export interface SeasonMarker {
  month: string;
  name: string;
}

export interface SeasonAnalysis {
  scope: ScopeInfo;
  period: PeriodInfo;
  window_days: number;
  /** "total" first, then the main categories. */
  columns: string[];
  events: EventUplift[];
  months: string[];
  revenue: CategoryRevenueSeries[];
  markers: SeasonMarker[];
}

// --- Analyses: promotions ---

export interface MeasureChange {
  actual: number;
  /** What the same days would have brought in ordinary weeks. */
  expected: number;
  change_pct: number | null;
}

export interface CampaignResult {
  name: string;
  kind: string;
  value: number;
  start: string;
  end: string;
  products: number;
  baseline_days: number;
  units: MeasureChange;
  revenue: MeasureChange;
  profit: MeasureChange;
  margin_pct: number | null;
  usual_margin_pct: number | null;
}

export interface PromotionsAnalysis {
  scope: ScopeInfo;
  period: PeriodInfo;
  baseline_weeks: number;
  campaigns: CampaignResult[];
}

// --- Customers: inactive members, card use, enrolments ---

export interface InactiveGroup {
  label: string;
  inactive: number;
  members: number;
  inactive_pct: number | null;
  /** Set for a county whose stores have all closed. */
  note?: string | null;
}

export interface InactiveMembers {
  county: NamedRef | null;
  as_of: string;
  cutoff: string;
  inactive_days: number;
  members_with_purchase: number;
  never_bought: number;
  inactive: number;
  inactive_pct: number | null;
  inactive_one_visit: number;
  /** The share without the counties whose stores have all closed. */
  inactive_pct_open_counties: number | null;
  closed_counties: string[];
  by_age: InactiveGroup[];
  by_county: InactiveGroup[];
}

export interface CardMonthShare {
  month: string;
  receipts_pct: number | null;
  revenue_pct: number | null;
}

export interface CardStoreShare {
  store: NamedRef;
  receipts: number;
  receipts_pct: number | null;
}

export interface CardSplit {
  county: NamedRef | null;
  period: PeriodInfo;
  receipts_pct: number | null;
  revenue_pct: number | null;
  basket_card: number | null;
  basket_without: number | null;
  monthly: CardMonthShare[];
  by_store: CardStoreShare[];
}

export interface Enrollments {
  county: NamedRef | null;
  period: PeriodInfo;
  months: string[];
  values: number[];
  total: number;
  previous_total: number | null;
  change_pct: number | null;
}

export interface AssistantAnswer {
  answer: string;
}
