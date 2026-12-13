/** Presentation helpers for inactive members, card use and enrolments. The figures come from the API. */
import type { CardStoreShare, InactiveGroup } from "../../api/types";
import type { BarListRow } from "../../components/charts/BarList";
import { formatInt, formatPct } from "../../lib/format";

/** Share of inactive members per group, on the 0-100% scale, with the counts under it. */
export function inactiveRows(rows: InactiveGroup[], ageLabels: boolean): BarListRow[] {
  return rows.map((row) => ({
    key: row.label,
    label: ageLabels ? (row.label === "necunoscut" ? "vârstă necunoscută" : `${row.label} ani`) : row.label,
    sublabel: `${formatInt(row.inactive)} din ${formatInt(row.members)}${row.note ? ` · ${row.note}` : ""}`,
    valueText: formatPct(row.inactive_pct),
    widthPct: row.inactive_pct ?? 0,
    tone: row.note ? "near" : "accent",
  }));
}

/** Stores by the share of receipts with a card, fewest first, on the 0-100% scale. */
export function cardStoreRows(rows: CardStoreShare[]): BarListRow[] {
  return rows.map((row) => ({
    key: row.store.slug,
    label: row.store.name,
    valueText: formatPct(row.receipts_pct),
    widthPct: row.receipts_pct ?? 0,
  }));
}

/** Summary line for new enrolments; skips YoY comparison when there is no non-overlapping prior period. */
export function enrolmentSummary(
  total: number,
  previous: number | null,
  changeText: string,
  months?: number,
): string {
  if (previous === null) {
    return months ? `${formatInt(total)} membri noi în ultimele ${months} luni` : `${formatInt(total)} membri noi`;
  }
  return `${formatInt(total)} membri noi, față de ${formatInt(previous)} în aceleași luni de anul trecut (${changeText})`;
}
