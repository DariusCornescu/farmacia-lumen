import type { NamedRef } from "../../api/types";
import type { Scope } from "../../lib/routes";

/** What every chart on the page is filtered by. */
export interface ChartFilters {
  scope: Scope;
  months: number;
  category: NamedRef | null;
}

export const METRIC_OPTIONS = [
  { value: "revenue" as const, label: "Venit" },
  { value: "units" as const, label: "Bucăți" },
];
