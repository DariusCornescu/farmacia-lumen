/** Presentation helpers for the customers page. The figures themselves come from the API. */
import type { AgeGroups } from "../../api/types";
import type { BarListRow } from "../../components/charts/BarList";
import { formatInt, formatPct } from "../../lib/format";

export function largestShare(rows: { shares: (number | null)[] }[]): number {
  return Math.max(0, ...rows.flatMap((row) => row.shares.map((share) => share ?? 0)));
}

/** Largest gap to the network, in either direction, so both colors use the same scale. */
export function largestGap(rows: { diff_pp: (number | null)[] }[]): number {
  return Math.max(0, ...rows.flatMap((row) => row.diff_pp.map((diff) => Math.abs(diff ?? 0))));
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
