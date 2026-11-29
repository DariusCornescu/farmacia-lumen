import { describe, expect, it } from "vitest";

import type { StoreProductivityRow } from "../../api/types";
import { axisMax, productivityRows } from "./storesView";

function row(slug: string, perSqm: number | null, rank: number | null): StoreProductivityRow {
  return {
    store: { slug, name: slug },
    store_status: perSqm === null ? "closed" : "open",
    sqm: 100,
    staff: 4,
    active_months: perSqm === null ? 0 : 6,
    revenue: 0,
    revenue_per_month: null,
    per_sqm: perSqm,
    per_staff: perSqm === null ? null : perSqm * 25,
    rank_sqm: rank,
    rank_staff: rank,
  };
}

describe("productivityRows", () => {
  const rows = [row("b", 800, 2), row("deva", null, null), row("a", 1000, 1)];

  it("puts the highest value first and a store closed all period last", () => {
    const bars = productivityRows(rows, "sqm", 900, 20);
    expect(bars.map((bar) => bar.key)).toEqual(["a", "b", "deva"]);
    expect(bars[0]).toMatchObject({ widthPct: 100, valueText: "1.000 lei", sublabel: "100 m² · locul 1 din 20" });
    expect(bars[2]).toMatchObject({ widthPct: 0, valueText: "—", sublabel: "100 m² · închisă în toată perioada" });
  });

  it("measures the bars against the median when it is the largest", () => {
    expect(axisMax(rows, "sqm", 1200)).toBe(1200);
    expect(productivityRows(rows, "staff", null, 20)[0].sublabel).toBe("4 angajați · locul 1 din 20");
  });
});
