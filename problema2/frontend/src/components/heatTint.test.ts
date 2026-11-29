import { describe, expect, it } from "vitest";

import { gapTint, heatStrength } from "./heatTint";

describe("heat tint", () => {
  it("grows with the value and stays within the readable range", () => {
    expect(heatStrength(0, 30)).toBe(5);
    expect(heatStrength(30, 30)).toBe(48);
    expect(heatStrength(15, 30)).toBeGreaterThan(heatStrength(5, 30));
  });

  it("uses no tint for missing values", () => {
    expect(heatStrength(null, 30)).toBe(0);
    expect(heatStrength(10, 0)).toBe(0);
  });

  it("tints above and below the reference in different hues, and no gap not at all", () => {
    expect(gapTint(1, 2)).toContain("--heat-above");
    expect(gapTint(-1, 2)).toContain("--heat-below");
    expect(gapTint(0, 2)).toBe("var(--color-surface)");
  });
});
