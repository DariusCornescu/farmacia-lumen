/** The measure shown on the map: revenue, profit or target attainment. */
import type { Measure, TargetStatus } from "../api/types";
import { EMPTY, formatLei, formatPct } from "./format";

export const MEASURE_PARAM = "masura";

export const MEASURES: { value: Measure; param: string; label: string }[] = [
  { value: "revenue", param: "venit", label: "Venit" },
  { value: "profit", param: "profit", label: "Profit" },
  { value: "target", param: "target", label: "Target" },
];

export const TARGET_LABEL: Record<TargetStatus, string> = {
  met: "țintă atinsă",
  near: "aproape de țintă",
  below: "sub țintă",
  no_data: "fără țintă în perioadă",
};

/** Measure named in the URL (?masura=venit|profit|target); revenue when missing or unknown. */
export function parseMeasure(value: string | null): Measure {
  return MEASURES.find((m) => m.param === value)?.value ?? "revenue";
}

export function measureParam(measure: Measure): string {
  return MEASURES.find((m) => m.value === measure)!.param;
}

export function measureLabel(measure: Measure): string {
  return MEASURES.find((m) => m.value === measure)!.label;
}

/** Full value for lists and tooltips: lei for revenue and profit, percent for target. */
export function formatMeasure(measure: Measure, value: number | null): string {
  return measure === "target" ? formatPct(value) : formatLei(value);
}

const oneDecimal = new Intl.NumberFormat("ro-RO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const integer = new Intl.NumberFormat("ro-RO", { maximumFractionDigits: 0 });

/** Short value written on the map: "3,3 mil.", "697 mii" or "94,3%". */
export function formatMeasureShort(measure: Measure, value: number | null): string {
  if (value === null) return EMPTY;
  if (measure === "target") return formatPct(value);
  if (Math.abs(value) >= 1_000_000) return `${oneDecimal.format(value / 1_000_000)} mil.`;
  return `${integer.format(value / 1000)} mii`;
}
