import { describe, expect, it } from "vitest";

import type { AgeGroups } from "../../api/types";
import { ageGroupRows, formatPoints, largestGap, largestShare } from "./customersView";

const groups: AgeGroups = {
  county: null,
  members: 1000,
  known: 900,
  groups: [
    { label: "18–24", members: 90, pct_of_known: 10, pct_of_all: 9 },
    { label: "25–34", members: 810, pct_of_known: 90, pct_of_all: 81 },
  ],
  unknown: { label: "necunoscut", members: 100, pct_of_known: null, pct_of_all: 10 },
};

describe("ageGroupRows", () => {
  it("shows percentages of known ages by default", () => {
    const rows = ageGroupRows(groups, false);
    expect(rows.map((row) => row.label)).toEqual(["18–24 ani", "25–34 ani"]);
    expect(rows[0].valueText).toBe("90 · 10,0%");
    expect(rows[1].widthPct).toBe(100);
  });

  it("adds the unknown ages and switches to percentages of all members", () => {
    const rows = ageGroupRows(groups, true);
    expect(rows).toHaveLength(3);
    expect(rows[0].valueText).toBe("90 · 9,0%");
    expect(rows[2]).toMatchObject({ label: "vârstă necunoscută", valueText: "100 · 10,0%", tone: "near" });
  });
});

describe("largest share", () => {
  it("finds the largest share in a table", () => {
    expect(largestShare([{ shares: [1, 30, null] }, { shares: [12, 4] }])).toBe(30);
  });
});

describe("gap to the network", () => {
  it("writes signed percentage points", () => {
    expect(formatPoints(0.4)).toBe("+0,4 pp");
    expect(formatPoints(-0.8)).toBe("−0,8 pp");
    expect(formatPoints(0)).toBe("0,0 pp");
    expect(formatPoints(null)).toBe("—");
  });

  it("scales both directions to the largest gap", () => {
    expect(largestGap([{ diff_pp: [0.4, -2.3] }, { diff_pp: [1.1, null] }])).toBe(2.3);
  });
});
