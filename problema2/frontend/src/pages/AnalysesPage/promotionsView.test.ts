import { describe, expect, it } from "vitest";

import type { CampaignResult } from "../../api/types";
import { direction, extraLei, offerText, verdict } from "./promotionsView";

const change = (actual: number, expected: number, change_pct: number | null) => ({ actual, expected, change_pct });

const blackFriday: CampaignResult = {
  name: "Black Friday -25% dermato",
  kind: "procent",
  value: 25,
  start: "2025-11-21",
  end: "2025-11-30",
  products: 34,
  baseline_days: 28,
  units: change(1828, 1000, 82.7),
  revenue: change(137300, 100000, 37.3),
  profit: change(35892, 68494, -47.6),
  margin_pct: 13.4,
  usual_margin_pct: 35.2,
};

describe("promotions helpers", () => {
  it("treats a change under 2% as no change", () => {
    expect(direction(change(101, 100, 1.3))).toBe("flat");
    expect(direction(change(150, 100, 50))).toBe("up");
    expect(direction(change(50, 100, -50))).toBe("down");
    expect(direction(change(5, 0, null))).toBe("flat");
  });

  it("writes what the campaign added or lost in lei", () => {
    expect(extraLei(blackFriday.profit)).toBe("−32.602 lei");
    expect(extraLei(blackFriday.revenue)).toBe("+37.300 lei");
  });

  it("answers in words whether sales and profit grew", () => {
    expect(verdict(blackFriday)).toBe("vinde mai mult, câștigă mai puțin");
  });

  it("names the offer", () => {
    expect(offerText(blackFriday)).toBe("−25%");
    expect(offerText({ ...blackFriday, kind: "suma", value: 20 })).toBe("−20 lei");
    expect(offerText({ ...blackFriday, kind: "2+1", value: 0 })).toBe("2+1");
  });
});
