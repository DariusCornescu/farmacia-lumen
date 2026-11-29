import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { labelBelow, LineChart, lineDomain, type LinePoint } from "./LineChart";

const points: LinePoint[] = [
  { key: "2026-08", tick: "aug", tickNote: "2026", title: "aug. 2026: 31,4%", value: 31.4 },
  { key: "2026-09", tick: "sep", title: "sep. 2026: fără date", value: null },
  { key: "2026-10", tick: "oct", title: "oct. 2026: 27,6%", value: 27.6 },
];

describe("lineDomain", () => {
  it("starts the axis a little under the smallest value, on a round number", () => {
    const { min, max } = lineDomain([27.6, 31.4, 32.4]);
    expect(min).toBeLessThan(27.6);
    expect(min).toBeGreaterThan(20);
    expect(Number.isInteger(min)).toBe(true);
    expect(max).toBeGreaterThan(32.4);
  });

  it("never starts below zero for positive values", () => {
    expect(lineDomain([0.5, 40]).min).toBe(0);
  });

  it("copes with a flat or empty series", () => {
    const flat = lineDomain([100, 100]);
    expect(flat.max).toBeGreaterThan(flat.min);
    expect(lineDomain([])).toEqual({ min: 0, max: 1 });
  });
});

describe("LineChart", () => {
  it("writes every value, breaks the line at a missing month and says where the axis starts", () => {
    const { container } = render(<LineChart points={points} format={(v) => v.toFixed(1)} label="Marjă pe lună" />);
    expect(screen.getByRole("img", { name: "Marjă pe lună" })).toBeInTheDocument();
    expect(screen.getByText("31.4")).toBeInTheDocument();
    expect(screen.getByText("27.6")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(container.querySelectorAll("circle")).toHaveLength(2);
    expect(container.querySelectorAll("path")).toHaveLength(2);
    expect(screen.getByText(/axa pornește de la/)).toBeInTheDocument();
  });
});

describe("labelBelow", () => {
  const margin = [32.7, 31.4, 27.6, 32.4, 32.4];

  it("writes the value under a dip, where the line would cross a label above", () => {
    expect(labelBelow(margin, 2)).toBe(true);
  });

  it("keeps the value above everywhere else, plateaus included", () => {
    expect(labelBelow(margin, 1)).toBe(false);
    expect(labelBelow(margin, 3)).toBe(false);
    expect(labelBelow(margin, 4)).toBe(false);
    expect(labelBelow([5, 5, 5], 1)).toBe(false);
  });

  it("looks only at the neighbors that exist", () => {
    expect(labelBelow([27, 30], 0)).toBe(true);
    expect(labelBelow([27, null, 30], 0)).toBe(false);
    expect(labelBelow([null, 27, null], 1)).toBe(false);
    expect(labelBelow([30, null], 1)).toBe(false);
  });
});
