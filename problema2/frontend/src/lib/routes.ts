/** Addresses of the app: every page and every level (country, county, store) has its own URL. */

export type Page = "harta" | "grafice" | "clienti";

export type Scope =
  | { level: "country" }
  | { level: "county"; county: string }
  | { level: "store"; store: string };

export const PAGES: { id: Page; label: string }[] = [
  { id: "harta", label: "Hartă" },
  { id: "grafice", label: "Grafice" },
  { id: "clienti", label: "Clienți" },
];

export const COUNTRY: Scope = { level: "country" };
export const PERIOD_PARAM = "luni";

export function scopeFromParams(params: { county?: string; store?: string }): Scope {
  if (params.store) return { level: "store", store: params.store };
  if (params.county) return { level: "county", county: params.county };
  return COUNTRY;
}

/**
 * Path of a page at a scope. The customers page stops at county level, so a store
 * scope falls back to the county of that store there (or to the country when unknown).
 */
export function pagePath(
  page: Page,
  scope: Scope,
  countyOfStore?: (store: string) => string | undefined,
): string {
  if (scope.level === "store" && page === "clienti") {
    const county = countyOfStore?.(scope.store);
    return county ? `/clienti/judet/${county}` : "/clienti";
  }
  if (scope.level === "store") return `/${page}/farmacie/${scope.store}`;
  if (scope.level === "county") return `/${page}/judet/${scope.county}`;
  return `/${page}`;
}

/** Keep only the period when moving between pages; other query parameters belong to one page. */
export function periodSearch(search: string): string {
  const value = new URLSearchParams(search).get(PERIOD_PARAM);
  return value ? `?${PERIOD_PARAM}=${value}` : "";
}

export function parsePeriod(value: string | null, allowed: number[], fallback: number): number {
  const parsed = Number(value);
  return allowed.includes(parsed) ? parsed : fallback;
}
