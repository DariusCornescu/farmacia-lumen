import { describe, expect, it } from "vitest";

import { weakestFirst } from "./RankedCharts";

describe("weakestFirst", () => {
  it("puts the lowest attainment first and stores without data last", () => {
    const rows = [
      { key: "militari", attainment_pct: 97.4 },
      { key: "deva", attainment_pct: null },
      { key: "tomis-nord", attainment_pct: 69.4 },
      { key: "pitesti", attainment_pct: 94.1 },
    ];
    expect(weakestFirst(rows).map((row) => row.key)).toEqual(["tomis-nord", "pitesti", "militari", "deva"]);
    expect(rows[0].key).toBe("militari");
  });
});
