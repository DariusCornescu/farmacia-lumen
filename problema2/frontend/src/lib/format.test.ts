import { describe, expect, it } from "vitest";

import { formatDelta, formatInt, formatLei, formatMonthRange, formatPct } from "./format";

// Intl may group digits with a non-breaking space; compare on normal spaces.
const plain = (text: string) => text.replace(/\s/g, " ");

describe("number formatting", () => {
  it("shows millions of lei with two decimals", () => {
    expect(plain(formatLei(47_680_504.42))).toBe("47,68 mil. lei");
  });

  it("shows smaller amounts as whole lei with a thousands separator", () => {
    expect(plain(formatLei(696_637.6))).toBe("696.638 lei");
  });

  it("formats counts, percentages and signed changes", () => {
    expect(formatInt(459_959)).toBe("459.959");
    expect(formatPct(94.8)).toBe("94,8%");
    expect(formatDelta(5.5)).toBe("+5,5%");
    expect(formatDelta(-2)).toBe("−2,0%");
  });

  it("shows a dash for missing values", () => {
    expect(formatLei(null)).toBe("—");
    expect(formatPct(null)).toBe("—");
    expect(formatDelta(null)).toBe("—");
  });
});

describe("formatMonthRange", () => {
  it("names the year once inside a single year", () => {
    expect(formatMonthRange(["2026-08", "2026-09", "2026-10"])).toBe("aug. – oct. 2026");
  });

  it("names both years across a year boundary", () => {
    expect(formatMonthRange(["2025-05", "2026-10"])).toBe("mai 2025 – oct. 2026");
  });
});
