import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { BarChart, type Bar } from "./BarChart";

const bars: Bar[] = [
  { key: "2026-08", tick: "aug", tickNote: "2026", title: "aug. 2026: 100 lei", value: 100, marker: 120 },
  { key: "2026-09", tick: "sep", title: "sep. 2026: 80 lei", value: 80 },
  { key: "2026-10", tick: "oct", title: "oct. 2026: fără date", value: null },
];

describe("BarChart", () => {
  it("draws one bar per value and writes the value on each", () => {
    const { container } = render(<BarChart bars={bars} format={(v) => `${v} lei`} label="Venit pe lună" />);
    expect(screen.getByRole("img", { name: "Venit pe lună" })).toBeInTheDocument();
    // Bars carry a tone; the transparent hover areas do not.
    expect(container.querySelectorAll("rect[data-tone]")).toHaveLength(2);
    expect(screen.getByText("100 lei")).toBeInTheDocument();
    expect(screen.getByText("80 lei")).toBeInTheDocument();
  });

  it("shows a dash instead of a bar for a missing value", () => {
    render(<BarChart bars={bars} format={(v) => `${v} lei`} label="Venit pe lună" />);
    expect(screen.getByText("—")).toBeInTheDocument();
  });

  it("labels every month and the year note", () => {
    render(<BarChart bars={bars} format={String} label="Venit pe lună" />);
    for (const tick of ["aug", "sep", "oct", "2026"]) expect(screen.getByText(tick)).toBeInTheDocument();
  });

  it("draws the reference line with its caption", () => {
    render(<BarChart bars={bars} format={String} label="Target" reference={{ value: 100, label: "țintă 100%" }} />);
    expect(screen.getByText("țintă 100%")).toBeInTheDocument();
  });
});
