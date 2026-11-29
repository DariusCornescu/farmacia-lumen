/** Addresses of the app: every page and every level (country, county, store) has its own URL. */

export type Page = "harta" | "grafice" | "clienti" | "analize";

/** Sections of the analyses page; each has its own address, e.g. /analize/stoc/judet/cluj. */
export type AnalysesSection = "stoc" | "promotii" | "sezon" | "cos" | "produse" | "farmacii";

export const ANALYSES_SECTIONS: { id: AnalysesSection; label: string }[] = [
  { id: "stoc", label: "Stoc" },
  { id: "promotii", label: "Promoții" },
  { id: "sezon", label: "Sezon" },
  { id: "cos", label: "Coș" },
  { id: "produse", label: "Produse" },
  { id: "farmacii", label: "Farmacii" },
];

export const DEFAULT_ANALYSES_SECTION: AnalysesSection = "stoc";

/** The part of an address before the level: a page, or the analyses page with one of its sections. */
export type PageBase = Page | `analize/${AnalysesSection}`;

export function isAnalysesSection(value: string | undefined): value is AnalysesSection {
  return ANALYSES_SECTIONS.some((section) => section.id === value);
}

export type Scope =
  | { level: "country" }
  | { level: "county"; county: string }
  | { level: "store"; store: string };

export const PAGES: { id: Page; label: string }[] = [
  { id: "harta", label: "Hartă" },
  { id: "grafice", label: "Grafice" },
  { id: "clienti", label: "Clienți" },
  { id: "analize", label: "Analize" },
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
 * The analyses page without a section opens on its first section.
 */
export function pagePath(
  page: PageBase,
  scope: Scope,
  countyOfStore?: (store: string) => string | undefined,
): string {
  const base = page === "analize" ? `analize/${DEFAULT_ANALYSES_SECTION}` : page;
  if (scope.level === "store" && page === "clienti") {
    const county = countyOfStore?.(scope.store);
    return county ? `/clienti/judet/${county}` : "/clienti";
  }
  if (scope.level === "store") return `/${base}/farmacie/${scope.store}`;
  if (scope.level === "county") return `/${base}/judet/${scope.county}`;
  return `/${base}`;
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
