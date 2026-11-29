import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

import type { Meta, PeriodInfo } from "../api/types";
import { parsePeriod, PERIOD_PARAM } from "../lib/routes";

/** The selected period lives in the URL (?luni=3|6|18) so links keep it. */
export function usePeriod(meta: Meta): { period: PeriodInfo; setPeriod: (length: number) => void } {
  const [searchParams, setSearchParams] = useSearchParams();
  const allowed = meta.periods.map((p) => p.length);
  const length = parsePeriod(searchParams.get(PERIOD_PARAM), allowed, meta.default_period);
  const period = meta.periods.find((p) => p.length === length) ?? meta.periods[0];

  const setPeriod = useCallback(
    (next: number) => {
      setSearchParams((current) => {
        const updated = new URLSearchParams(current);
        updated.set(PERIOD_PARAM, String(next));
        return updated;
      });
    },
    [setSearchParams],
  );

  return { period, setPeriod };
}
