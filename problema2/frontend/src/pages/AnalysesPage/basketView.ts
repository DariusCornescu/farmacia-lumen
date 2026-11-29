/** Presentation helpers for the basket section. The figures themselves come from the API. */
import type { ProductPairRow, SubcategoryAloneRow } from "../../api/types";
import type { BarListRow } from "../../components/charts/BarList";
import { formatFixed } from "../../lib/chartFormat";
import { formatInt, formatPct } from "../../lib/format";

/** Subcategories by how often they are the only thing on the receipt; bars on the 0-100% scale. */
export function aloneRows(rows: SubcategoryAloneRow[]): BarListRow[] {
  return rows.map((row) => ({
    key: row.subcategory,
    label: row.subcategory,
    sublabel: `${formatInt(row.single_receipts)} bonuri doar cu ea, din ${formatInt(row.receipts)}`,
    valueText: formatPct(row.alone_pct),
    widthPct: row.alone_pct ?? 0,
  }));
}

/** "de 2,4 ori mai des" */
export function liftText(lift: number): string {
  return `de ${formatFixed(lift, 1)} ori mai des`;
}

/** Product pairs, strongest link first, with what chance alone would give. */
export function pairRows(rows: ProductPairRow[]): BarListRow[] {
  const strongest = Math.max(0, ...rows.map((row) => row.lift));
  return rows.map((row) => ({
    key: `${row.a}|${row.b}`,
    label: `${row.a} + ${row.b}`,
    sublabel: `${formatInt(row.together)} bonuri împreună; fără legătură ar fi fost ~${formatFixed(row.expected, 0)}`,
    valueText: liftText(row.lift),
    widthPct: strongest > 0 ? (100 * row.lift) / strongest : 0,
  }));
}
