/** Presentation helpers for the customers page. The figures themselves come from the API. */
import type { AgeGroups } from "../../api/types";
import type { BarListRow } from "../../components/charts/BarList";
import { formatInt, formatPct } from "../../lib/format";

const HEAT_MIN = 5;
const HEAT_RANGE = 43;

/**
 * How strongly to tint a table cell, as a percentage of the accent color.
 * Scaled to the largest value in the table and capped so the text stays readable.
 */
export function heatStrength(value: number | null, largest: number): number {
  if (value === null || largest <= 0) return 0;
  return Math.round(HEAT_MIN + HEAT_RANGE * Math.min(value / largest, 1));
}

export function largestShare(rows: { shares: (number | null)[] }[]): number {
  return Math.max(0, ...rows.flatMap((row) => row.shares.map((share) => share ?? 0)));
}

/** Cell background for a share: a stronger accent tint means a larger share. */
export function shareTint(value: number | null, largest: number): string {
  return `color-mix(in srgb, var(--color-accent) ${heatStrength(value, largest)}%, var(--color-surface))`;
}

/** Largest gap to the network, in either direction, so both colors use the same scale. */
export function largestGap(rows: { diff_pp: (number | null)[] }[]): number {
  return Math.max(0, ...rows.flatMap((row) => row.diff_pp.map((diff) => Math.abs(diff ?? 0))));
}

/** Cell background for a gap: one hue above the network, another below, stronger the larger the gap. */
export function gapTint(value: number | null, largest: number): string {
  if (value === null || value === 0) return "var(--color-surface)";
  const hue = value > 0 ? "var(--heat-above)" : "var(--heat-below)";
  return `color-mix(in srgb, ${hue} ${heatStrength(Math.abs(value), largest)}%, var(--color-surface))`;
}

/** Signed percentage points: 0.4 -> "+0,4 pp", -0.8 -> "−0,8 pp". */
export function formatPoints(value: number | null): string {
  if (value === null) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${Math.abs(value).toFixed(1).replace(".", ",")} pp`;
}

/**
 * Rows for the age-group bars. With the unknown ages shown, every percentage is out of all
 * members and the "necunoscut" row is added; otherwise percentages are out of known ages only.
 */
export function ageGroupRows(data: AgeGroups, includeUnknown: boolean): BarListRow[] {
  const groups = includeUnknown ? [...data.groups, data.unknown] : data.groups;
  const share = (row: (typeof groups)[number]) => (includeUnknown ? row.pct_of_all : row.pct_of_known) ?? 0;
  const largest = Math.max(0, ...groups.map(share));
  return groups.map((row) => ({
    key: row.label,
    label: row.label === data.unknown.label ? "vârstă necunoscută" : `${row.label} ani`,
    valueText: `${formatInt(row.members)} · ${formatPct(share(row))}`,
    widthPct: largest > 0 ? (100 * share(row)) / largest : 0,
    tone: row.label === data.unknown.label ? "near" : "accent",
  }));
}
