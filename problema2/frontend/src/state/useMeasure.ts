import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

import type { Measure } from "../api/types";
import { MEASURE_PARAM, measureParam, parseMeasure } from "../lib/measure";

/** The map measure lives in the URL (?masura=) so a shared link shows the same view. */
export function useMeasure(): { measure: Measure; setMeasure: (next: Measure) => void } {
  const [searchParams, setSearchParams] = useSearchParams();
  const measure = parseMeasure(searchParams.get(MEASURE_PARAM));

  const setMeasure = useCallback(
    (next: Measure) => {
      setSearchParams((current) => {
        const updated = new URLSearchParams(current);
        updated.set(MEASURE_PARAM, measureParam(next));
        return updated;
      });
    },
    [setSearchParams],
  );

  return { measure, setMeasure };
}
