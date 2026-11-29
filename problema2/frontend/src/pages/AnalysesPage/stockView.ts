/** Presentation helpers for the stock section. The figures themselves come from the API. */
import type { StockStatus } from "../../api/types";
import { formatFixed } from "../../lib/chartFormat";

export const STOCK_STATUSES: StockStatus[] = ["lipsa", "putin", "bine", "mult"];

export const STATUS_LABEL: Record<StockStatus, string> = {
  lipsa: "Lipsă",
  putin: "Puțin",
  bine: "Bine",
  mult: "Prea mult",
};

/** A mark next to each label, so the status never relies on color alone. */
export const STATUS_MARK: Record<StockStatus, string> = {
  lipsa: "●",
  putin: "◐",
  bine: "○",
  mult: "▲",
};

export const STATUS_PARAM = "stare";
export const PAGE_PARAM = "pagina";

/** Statuses picked in the URL (?stare=lipsa,putin); all of them when none or none valid. */
export function parseStatuses(value: string | null): StockStatus[] {
  const picked = (value ?? "").split(",").filter((part): part is StockStatus => STOCK_STATUSES.includes(part as StockStatus));
  return picked.length > 0 ? STOCK_STATUSES.filter((status) => picked.includes(status)) : STOCK_STATUSES;
}

/** The URL value for a set of statuses; null when all are picked, so the address stays short. */
export function statusesParam(statuses: StockStatus[]): string | null {
  return statuses.length === STOCK_STATUSES.length ? null : STOCK_STATUSES.filter((s) => statuses.includes(s)).join(",");
}

/** Toggles one status; the last picked one cannot be removed, so the list never ends up empty. */
export function toggleStatus(statuses: StockStatus[], status: StockStatus): StockStatus[] {
  if (!statuses.includes(status)) return STOCK_STATUSES.filter((s) => s === status || statuses.includes(s));
  if (statuses.length === 1) return statuses;
  return statuses.filter((s) => s !== status);
}

export function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page > 0 ? page : 1;
}

export function formatDays(value: number | null): string {
  return value === null ? "—" : formatFixed(value, 1);
}

/** "2026-11" -> "nov." for the seasonal demand column. */
export function shortMonthName(month: string): string {
  const names = ["ian.", "feb.", "mar.", "apr.", "mai", "iun.", "iul.", "aug.", "sep.", "oct.", "nov.", "dec."];
  return names[Number(month.slice(5, 7)) - 1] ?? month;
}
