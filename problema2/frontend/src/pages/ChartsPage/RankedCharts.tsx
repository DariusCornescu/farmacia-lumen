import { useState } from "react";

import { useChart } from "../../api/hooks";
import type { AttainmentChart as AttainmentData, CategoryBreakdown, Metric, TopProducts } from "../../api/types";
import { BarChart, type Bar } from "../../components/charts/BarChart";
import { BarList, type BarListRow } from "../../components/charts/BarList";
import { ChartCard } from "../../components/charts/ChartCard";
import { SegmentedControl } from "../../components/SegmentedControl";
import { formatFixed, monthTicks } from "../../lib/chartFormat";
import { formatInt, formatLei, formatMonth, formatPct } from "../../lib/format";
import { METRIC_OPTIONS, type ChartFilters } from "./chartFilters";

const TOP_PRODUCTS = 10;

function metricText(metric: Metric, row: { revenue: number; units: number }): string {
  return metric === "revenue" ? formatLei(row.revenue) : `${formatInt(row.units)} buc.`;
}

/** Bar lengths relative to the largest value in the list. */
function relativeWidths(values: number[]): number[] {
  const largest = Math.max(0, ...values);
  return values.map((value) => (largest > 0 ? (100 * Math.max(value, 0)) / largest : 0));
}

/** Revenue or units per category; with a category selected, per subcategory of it. */
export function CategoryChart({ filters }: { filters: ChartFilters }) {
  const [metric, setMetric] = useState<Metric>("revenue");
  const query = useChart<CategoryBreakdown>("categories", filters.scope, filters.months, filters.category?.slug ?? null, {
    metric,
  });
  const data = query.data;
  const widths = relativeWidths((data?.rows ?? []).map((row) => row[metric]));
  const rows: BarListRow[] = (data?.rows ?? []).map((row, index) => ({
    key: row.slug,
    label: row.name,
    valueText: `${metricText(metric, row)} · ${formatPct(row.share_pct)}`,
    widthPct: widths[index],
  }));
  const measureName = metric === "revenue" ? "Venit" : "Bucăți";
  const title = filters.category ? `${measureName} pe subcategorie` : `${measureName} pe categorie`;

  return (
    <ChartCard
      title={title}
      subtitle={`${filters.category ? `Subcategoriile din ${filters.category.name}` : "Toate categoriile principale"}, cu ponderea din total`}
      query={query}
      isEmpty={(loaded) => loaded.rows.every((row) => !row.revenue && !row.units)}
      controls={<SegmentedControl label="Măsură" options={METRIC_OPTIONS} value={metric} onChange={setMetric} />}
    >
      {(_data, size) => <BarList rows={rows} size={size} />}
    </ChartCard>
  );
}

/** Best-selling products by revenue or units, inside the selected category when there is one. */
export function TopProductsChart({ filters }: { filters: ChartFilters }) {
  const [metric, setMetric] = useState<Metric>("revenue");
  const query = useChart<TopProducts>("top-products", filters.scope, filters.months, filters.category?.slug ?? null, {
    metric,
    limit: TOP_PRODUCTS,
  });
  const products = query.data?.rows ?? [];
  const widths = relativeWidths(products.map((row) => row[metric]));
  const rows: BarListRow[] = products.map((row, index) => ({
    key: String(row.id),
    label: row.name,
    sublabel: row.category,
    valueText: metricText(metric, row),
    widthPct: widths[index],
  }));

  return (
    <ChartCard
      title="Cele mai vândute produse"
      subtitle={`Primele ${TOP_PRODUCTS} după ${metric === "revenue" ? "venit" : "bucăți"}${filters.category ? `, din ${filters.category.name}` : ""}`}
      query={query}
      isEmpty={(loaded) => loaded.rows.length === 0 || loaded.rows.every((row) => !row.revenue && !row.units)}
      controls={<SegmentedControl label="Măsură" options={METRIC_OPTIONS} value={metric} onChange={setMetric} />}
    >
      {(_data, size) => <BarList rows={rows} size={size} />}
    </ChartCard>
  );
}

const ATTAINMENT_AXIS_MIN = 110;

/** Stores from the lowest attainment up, so the one that needs attention is the first row. No data goes last. */
export function weakestFirst<T extends { attainment_pct: number | null }>(rows: T[]): T[] {
  return [...rows].sort((a, b) => (a.attainment_pct ?? Infinity) - (b.attainment_pct ?? Infinity));
}

/** Target attainment per store; for a single store it becomes attainment per month. */
export function AttainmentChart({ filters }: { filters: ChartFilters }) {
  // Targets are not split by category, so this chart ignores the category filter.
  const query = useChart<AttainmentData>("target-attainment", filters.scope, filters.months, null);
  const data = query.data;
  const byMonth = data?.mode === "by_month";
  const categoryNote = filters.category ? " · toate categoriile" : "";

  const renderChart = (loaded: AttainmentData, size: "card" | "modal") => {
    if (loaded.mode === "by_month") {
      const ticks = monthTicks(loaded.rows.map((row) => row.key));
      const bars: Bar[] = loaded.rows.map((row, index) => ({
        key: row.key,
        tick: ticks[index].label,
        tickNote: ticks[index].year,
        value: row.attainment_pct,
        tone: row.status === "no_data" ? "accent" : row.status,
        title: `${formatMonth(row.key)}: ${formatPct(row.attainment_pct)} (${formatLei(row.revenue)} din ${formatLei(row.target)})`,
      }));
      return (
        <BarChart
          bars={bars}
          format={(value) => formatFixed(value, 1)}
          label="Realizarea targetului pe lună"
          size={size}
          reference={{ value: 100, label: "țintă 100%" }}
        />
      );
    }
    const axisMax = Math.max(ATTAINMENT_AXIS_MIN, ...loaded.rows.map((row) => row.attainment_pct ?? 0));
    const rows: BarListRow[] = weakestFirst(loaded.rows).map((row) => ({
      key: row.key,
      label: row.label,
      valueText: formatPct(row.attainment_pct),
      widthPct: (100 * (row.attainment_pct ?? 0)) / axisMax,
      tone: row.status === "no_data" ? "accent" : row.status,
    }));
    return <BarList rows={rows} size={size} marker={{ atPct: (100 * 100) / axisMax, label: "linia verticală = 100% din target" }} />;
  };

  return (
    <ChartCard
      title={byMonth ? "Realizarea targetului pe lună" : "Realizarea targetului pe farmacie"}
      subtitle={`% din target${byMonth ? "" : ", de la cea mai slabă la cea mai bună"}${categoryNote}`}
      query={query}
      isEmpty={(loaded) => loaded.rows.length === 0}
    >
      {renderChart}
    </ChartCard>
  );
}
