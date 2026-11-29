/** Presentation helpers for the products section. The figures themselves come from the API. */
import type { CategoryPrices, CategoryProfit, PriceBand } from "../../api/types";
import type { BarListRow } from "../../components/charts/BarList";
import { formatLei, formatPct } from "../../lib/format";

const HEAT_MIN = 10;
const HEAT_RANGE = 60;

/** The most products any cell of the price table holds. */
export function largestBand(rows: CategoryPrices[]): number {
  return Math.max(0, ...rows.flatMap((row) => row.bands.map((band) => band.length)));
}

/** How strongly to tint a cell, as a percentage of the accent color; empty cells stay blank. */
export function bandStrength(count: number, largest: number): number {
  if (count === 0 || largest <= 0) return 0;
  return Math.round(HEAT_MIN + (HEAT_RANGE * count) / largest);
}

/** Dark cells need light text to keep the contrast. */
export function needsLightText(strength: number): boolean {
  return strength >= 45;
}

export function bandTitle(category: string, band: PriceBand): string {
  return `${category} · ${band.label} lei`;
}

/** Profit per category as bars, with the margin written next to the value. */
export function profitRows(rows: CategoryProfit[]): BarListRow[] {
  const largest = Math.max(0, ...rows.map((row) => row.profit));
  return rows.map((row) => ({
    key: row.category.slug,
    label: row.category.name,
    valueText: `${formatLei(row.profit)} · marjă ${formatPct(row.margin_pct)}`,
    widthPct: largest > 0 ? (100 * Math.max(row.profit, 0)) / largest : 0,
  }));
}
