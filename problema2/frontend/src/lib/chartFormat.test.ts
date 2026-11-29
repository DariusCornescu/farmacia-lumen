import { describe, expect, it } from "vitest";

import { formatFixed, formatScaled, monthTicks, pickScale, unitLabel } from "./chartFormat";

describe("pickScale", () => {
  it("uses millions with two decimals when there is room", () => {
    const scale = pickScale(2_952_444, 6);
    expect(scale).toEqual({ divisor: 1_000_000, unit: "mil.", decimals: 2 });
    expect(formatScaled(2_952_444, scale)).toBe("2,95");
  });

  it("drops to one decimal when many bars share the width", () => {
    expect(formatScaled(2_952_444, pickScale(2_952_444, 18))).toBe("3,0");
  });

  it("uses thousands for store-level figures", () => {
    expect(formatScaled(113_400, pickScale(113_400, 18))).toBe("113");
    expect(formatScaled(28_722, pickScale(28_722, 6))).toBe("28,7");
  });

  it("keeps small numbers as they are", () => {
    const scale = pickScale(960, 18);
    expect(formatScaled(960, scale)).toBe("960");
    expect(unitLabel(scale, "bonuri")).toBe("bonuri");
  });

  it("names the unit once for the subtitle", () => {
    expect(unitLabel(pickScale(2_000_000, 6), "lei")).toBe("mil. lei");
  });
});

describe("formatFixed", () => {
  it("keeps the requested decimals", () => {
    expect(formatFixed(98.25, 2)).toBe("98,25");
    expect(formatFixed(31.46, 1)).toBe("31,5");
  });
});

describe("monthTicks", () => {
  it("shows the year under the first month and under every January", () => {
    const ticks = monthTicks(["2025-11", "2025-12", "2026-01", "2026-02"]);
    expect(ticks.map((t) => t.label)).toEqual(["nov", "dec", "ian", "feb"]);
    expect(ticks.map((t) => t.year)).toEqual(["2025", null, "2026", null]);
  });
});
