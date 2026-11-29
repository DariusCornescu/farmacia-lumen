import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

import type { Meta, NamedRef } from "../api/types";

export const CATEGORY_PARAM = "categorie";

/** The category filter of the charts page lives in the URL (?categorie=slug). */
export function useCategory(meta: Meta): { category: NamedRef | null; setCategory: (slug: string | null) => void } {
  const [searchParams, setSearchParams] = useSearchParams();
  const slug = searchParams.get(CATEGORY_PARAM);
  const category = meta.categories.find((c) => c.slug === slug) ?? null;

  const setCategory = useCallback(
    (next: string | null) => {
      setSearchParams((current) => {
        const updated = new URLSearchParams(current);
        if (next) updated.set(CATEGORY_PARAM, next);
        else updated.delete(CATEGORY_PARAM);
        return updated;
      });
    },
    [setSearchParams],
  );

  return { category, setCategory };
}
