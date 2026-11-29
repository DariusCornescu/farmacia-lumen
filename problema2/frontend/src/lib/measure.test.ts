import { describe, expect, it } from "vitest";

import { formatMeasure, formatMeasureShort, measureParam, parseMeasure } from "./measure";

const plain = (text: string) => text.replace(/\s/g, " ");

describe("measure in the URL", () => {
  it("reads the Romanian parameter values", () => {
    expect(parseMeasure("venit")).toBe("revenue");
    expect(parseMeasure("profit")).toBe("profit");
    expect(parseMeasure("target")).toBe("target");
  });

  it("falls back to revenue for a missing or unknown value", () => {
    expect(parseMeasure(null)).toBe("revenue");
    expect(parseMeasure("altceva")).toBe("revenue");
  });

  it("writes the parameter back", () => {
    expect(measureParam("revenue")).toBe("venit");
  });
});

describe("measure formatting", () => {
  it("shows lei for revenue and profit and percent for target", () => {
    expect(plain(formatMeasure("revenue", 3_345_036.91))).toBe("3,35 mil. lei");
    expect(formatMeasure("target", 94.3)).toBe("94,3%");
  });

  it("shortens values written on the map", () => {
    expect(plain(formatMeasureShort("revenue", 3_345_036.91))).toBe("3,3 mil.");
    expect(plain(formatMeasureShort("profit", 696_637.6))).toBe("697 mii");
    expect(formatMeasureShort("target", 94.3)).toBe("94,3%");
    expect(formatMeasureShort("revenue", null)).toBe("—");
  });
});
