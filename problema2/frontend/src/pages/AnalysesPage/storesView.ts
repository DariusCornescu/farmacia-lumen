/** Presentation helpers for the stores section. The figures themselves come from the API. */
import type { StoreProductivityRow } from "../../api/types";
import type { BarListRow } from "../../components/charts/BarList";
import { formatInt } from "../../lib/format";

export type Productivity = "sqm" | "staff";

const VALUE: Record<Productivity, (row: StoreProductivityRow) => number | null> = {
  sqm: (row) => row.per_sqm,
  staff: (row) => row.per_staff,
};

const RANK: Record<Productivity, (row: StoreProductivityRow) => number | null> = {
  sqm: (row) => row.rank_sqm,
  staff: (row) => row.rank_staff,
};

function sizeText(kind: Productivity, row: StoreProductivityRow): string {
  return kind === "sqm" ? `${formatInt(row.sqm)} m²` : `${formatInt(row.staff)} angajați`;
}

/** Longest bar: the largest value or the network median, whichever is larger. */
export function axisMax(rows: StoreProductivityRow[], kind: Productivity, median: number | null): number {
  return Math.max(0, median ?? 0, ...rows.map((row) => VALUE[kind](row) ?? 0));
}

/** Bars per store, highest first, with the size of the store and its place in the network. */
export function productivityRows(
  rows: StoreProductivityRow[],
  kind: Productivity,
  median: number | null,
  ranked: number,
): BarListRow[] {
  const top = axisMax(rows, kind, median);
  const sorted = [...rows].sort((a, b) => (VALUE[kind](b) ?? -1) - (VALUE[kind](a) ?? -1));
  return sorted.map((row) => {
    const value = VALUE[kind](row);
    const rank = RANK[kind](row);
    const place = rank === null ? "închisă în toată perioada" : `locul ${rank} din ${ranked}`;
    return {
      key: row.store.slug,
      label: row.store.name,
      sublabel: `${sizeText(kind, row)} · ${place}`,
      valueText: value === null ? "—" : `${formatInt(value)} lei`,
      widthPct: value === null || top <= 0 ? 0 : (100 * value) / top,
    };
  });
}
