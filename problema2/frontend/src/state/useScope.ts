import { useParams } from "react-router-dom";

import type { CountyMeta, Meta, StoreMeta } from "../api/types";
import { scopeFromParams, type Scope } from "../lib/routes";

export interface ResolvedScope {
  scope: Scope;
  county: CountyMeta | null;
  store: StoreMeta | null;
  /** False when the URL names a county or store that does not exist. */
  found: boolean;
}

/** The scope named by the URL, looked up in the lists from the API. */
export function useScope(meta: Meta): ResolvedScope {
  const scope = scopeFromParams(useParams<{ county?: string; store?: string }>());
  if (scope.level === "country") return { scope, county: null, store: null, found: true };

  if (scope.level === "store") {
    const store = meta.stores.find((s) => s.slug === scope.store) ?? null;
    const county = store ? (meta.counties.find((c) => c.slug === store.county_slug) ?? null) : null;
    return { scope, county, store, found: store !== null };
  }
  const county = meta.counties.find((c) => c.slug === scope.county) ?? null;
  return { scope, county, store: null, found: county !== null };
}
