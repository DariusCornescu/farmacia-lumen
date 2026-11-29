import { keepPreviousData, useQuery } from "@tanstack/react-query";

import type { Scope } from "../lib/routes";
import { apiGet, type QueryParams } from "./client";
import type { MapResponse, Measure, Meta, SummaryResponse } from "./types";

/** Query parameters the API uses to describe a scope. */
export function scopeParams(scope: Scope): QueryParams {
  if (scope.level === "store") return { store: scope.store };
  if (scope.level === "county") return { county: scope.county };
  return {};
}

/** Selector lists and period definitions; they never change while the app is open. */
export function useMeta() {
  return useQuery({ queryKey: ["meta"], queryFn: () => apiGet<Meta>("/meta"), staleTime: Infinity });
}

/** The four indicators and the detail block of a scope. Old figures stay visible while new ones load. */
export function useSummary(scope: Scope, months: number, measure: Measure = "revenue") {
  const params = { ...scopeParams(scope), months, measure };
  return useQuery({
    queryKey: ["summary", params],
    queryFn: () => apiGet<SummaryResponse>("/summary", params),
    placeholderData: keepPreviousData,
  });
}

/** County values and store points for the map. */
export function useMap(months: number, measure: Measure) {
  const params = { months, measure };
  return useQuery({
    queryKey: ["map", params],
    queryFn: () => apiGet<MapResponse>("/map", params),
    placeholderData: keepPreviousData,
  });
}

/** One chart of the charts page. `extra` carries chart-specific parameters such as the metric. */
export function useChart<T>(
  chart: string,
  scope: Scope,
  months: number,
  category: string | null,
  extra: QueryParams = {},
) {
  const params = { ...scopeParams(scope), months, category, ...extra };
  return useQuery({
    queryKey: ["chart", chart, params],
    queryFn: () => apiGet<T>(`/charts/${chart}`, params),
    placeholderData: keepPreviousData,
  });
}

/** One block of the customers page; `params` holds the county and, where it applies, the period. */
export function useCustomers<T>(block: string, params: QueryParams = {}) {
  return useQuery({
    queryKey: ["customers", block, params],
    queryFn: () => apiGet<T>(`/customers/${block}`, params),
    placeholderData: keepPreviousData,
  });
}

/** One block of the analyses page; the scope and period apply like everywhere else. */
export function useAnalysis<T>(block: string, scope: Scope, months: number, extra: QueryParams = {}) {
  const params = { ...scopeParams(scope), months, ...extra };
  return useQuery({
    queryKey: ["analyses", block, params],
    queryFn: () => apiGet<T>(`/analyses/${block}`, params),
    placeholderData: keepPreviousData,
  });
}
