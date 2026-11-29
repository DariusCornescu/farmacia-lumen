import { describe, expect, it } from "vitest";

import type { CategoryPrices } from "../../api/types";
import { gridValues } from "../../components/charts/MultiLineChart";
import { bandStrength, bandTitle, largestBand, needsLightText, profitRows } from "./productsView";

const row = (counts: number[]): CategoryPrices => ({
  category: { slug: "otc", name: "Medicamente OTC" },
  bands: counts.map((count) => Array.from({ length: count }, (_, i) => ({ name: `p${i}`, price: 10 + i }))),
  products: counts.reduce((a, b) => a + b, 0),
  min_price: 10,
  median_price: 20,
  max_price: 40,
  median_change_pct: 5.8,
});

describe("price table tint", () => {
  it("scales to the fullest cell and leaves empty cells blank", () => {
    const rows = [row([23, 21, 0]), row([3, 2, 4])];
    expect(largestBand(rows)).toBe(23);
    expect(bandStrength(0, 23)).toBe(0);
    expect(bandStrength(23, 23)).toBe(70);
    expect(bandStrength(1, 23)).toBeLessThan(15);
  });

  it("switches to light text on dark cells", () => {
    expect(needsLightText(70)).toBe(true);
    expect(needsLightText(20)).toBe(false);
  });

  it("names a cell by category and band", () => {
    expect(bandTitle("Igienă", { label: "sub 25", low: 0, high: 25 })).toBe("Igienă · sub 25 lei");
  });
});

describe("profitRows", () => {
  it("writes the profit with the margin and scales bars to the largest profit", () => {
    const rows = profitRows([
      { category: { slug: "a", name: "A" }, revenue: 1000, profit: 300, margin_pct: 30 },
      { category: { slug: "b", name: "B" }, revenue: 500, profit: 150, margin_pct: 30 },
    ]);
    expect(rows[0]).toMatchObject({ widthPct: 100, valueText: "300 lei · marjă 30,0%" });
    expect(rows[1].widthPct).toBe(50);
  });
});

describe("gridValues", () => {
  it("picks round steps inside the axis range", () => {
    expect(gridValues(25, 34)).toEqual([25, 27.5, 30, 32.5]);
    expect(gridValues(26, 34)).toEqual([26, 28, 30, 32, 34]);
    expect(gridValues(0, 100)).toEqual([0, 25, 50, 75, 100]);
  });
});
