import { useChart } from "../../api/hooks";
import type { ChartSeries, RevenueSeries } from "../../api/types";
import { BarChart, type Bar } from "../../components/charts/BarChart";
import { ChartCard } from "../../components/charts/ChartCard";
import { LineChart } from "../../components/charts/LineChart";
import { formatFixed, formatScaled, monthTicks, pickScale, unitLabel } from "../../lib/chartFormat";
import { formatInt, formatLei, formatMonth, formatPct } from "../../lib/format";
import type { ChartFilters } from "./chartFilters";

/** Revenue per month with the monthly target marked on each bar. */
export function RevenueChart({ filters }: { filters: ChartFilters }) {
  const query = useChart<RevenueSeries>("revenue-monthly", filters.scope, filters.months, filters.category?.slug ?? null);
  const points = query.data?.points ?? [];
  const hasTarget = points.some((p) => p.target !== null);
  const scale = pickScale(Math.max(0, ...points.map((p) => Math.max(p.revenue, p.target ?? 0))), points.length);
  const ticks = monthTicks(points.map((p) => p.month));

  const targetNote = hasTarget
    ? " · liniuța de pe fiecare bară este targetul lunii"
    : filters.category
      ? " · targetul nu e împărțit pe categorii"
      : "";
  const bars: Bar[] = points.map((point, index) => ({
    key: point.month,
    tick: ticks[index].label,
    tickNote: ticks[index].year,
    value: point.revenue,
    marker: point.target,
    title:
      `${formatMonth(point.month)}: ${formatLei(point.revenue)}` +
      (point.target !== null ? `, target ${formatLei(point.target)}` : ""),
  }));

  return (
    <ChartCard
      title="Venit pe lună"
      subtitle={`${unitLabel(scale, "lei")}${targetNote}`}
      query={query}
      isEmpty={(data) => data.points.every((p) => !p.revenue)}
    >
      {(_data, size) => (
        <BarChart bars={bars} format={(value) => formatScaled(value, scale)} label="Venit pe lună" size={size} />
      )}
    </ChartCard>
  );
}

type SeriesKind = "margin" | "receipts" | "basket" | "units";

interface SeriesSpec {
  chart: string;
  title: string;
  /**
   * Bars where the size of the value matters (receipts, units); a line where only the change does
   * (margin, average receipt): those move a few percent, which bars from zero would hide.
   */
  shape: "bars" | "line";
  /** Builds the subtitle and the on-bar and hover formats from the loaded values. */
  describe: (max: number, count: number) => { subtitle: string; onBar: (v: number) => string; full: (v: number) => string };
}

const SERIES: Record<SeriesKind, SeriesSpec> = {
  margin: {
    chart: "margin-monthly",
    title: "Marjă pe lună",
    shape: "line",
    describe: () => ({
      subtitle: "% din venit rămas ca profit",
      onBar: (v) => formatFixed(v, 1),
      full: (v) => formatPct(v),
    }),
  },
  receipts: {
    chart: "receipts-monthly",
    title: "Bonuri pe lună",
    shape: "bars",
    describe: (max, count) => {
      const scale = pickScale(max, count);
      return {
        subtitle: unitLabel(scale, "bonuri"),
        onBar: (v) => formatScaled(v, scale),
        full: (v) => `${formatInt(v)} bonuri`,
      };
    },
  },
  basket: {
    chart: "basket-monthly",
    title: "Bon mediu",
    shape: "line",
    describe: (_max, count) => ({
      subtitle: "venit net pe total bonuri (inclusiv retururi)",
      onBar: (v) => formatFixed(v, count > 8 ? 1 : 2),
      full: (v) => `${formatFixed(v, 2)} lei`,
    }),
  },
  units: {
    chart: "units-monthly",
    title: "Cantități vândute pe lună",
    shape: "bars",
    describe: (max, count) => {
      const scale = pickScale(max, count);
      return {
        subtitle: `${unitLabel(scale, "bucăți")}, retururile scăzute`,
        onBar: (v) => formatScaled(v, scale),
        full: (v) => `${formatInt(v)} bucăți`,
      };
    },
  },
};

/** One value per month of the selected period: margin, receipts, average receipt or units. */
export function MonthlyChart({ kind, filters }: { kind: SeriesKind; filters: ChartFilters }) {
  const spec = SERIES[kind];
  const query = useChart<ChartSeries>(spec.chart, filters.scope, filters.months, filters.category?.slug ?? null);
  const points = query.data?.points ?? [];
  const formats = spec.describe(Math.max(0, ...points.map((p) => p.value ?? 0)), points.length);
  const ticks = monthTicks(points.map((p) => p.month));

  const bars: Bar[] = points.map((point, index) => ({
    key: point.month,
    tick: ticks[index].label,
    tickNote: ticks[index].year,
    value: point.value,
    title: `${formatMonth(point.month)}: ${point.value === null ? "fără date" : formats.full(point.value)}`,
  }));

  return (
    <ChartCard
      title={spec.title}
      subtitle={formats.subtitle}
      query={query}
      isEmpty={(data) => data.points.every((p) => !p.value)}
    >
      {(_data, size) =>
        spec.shape === "line" ? (
          <LineChart points={bars} format={formats.onBar} label={spec.title} size={size} />
        ) : (
          <BarChart bars={bars} format={formats.onBar} label={spec.title} size={size} />
        )
      }
    </ChartCard>
  );
}
