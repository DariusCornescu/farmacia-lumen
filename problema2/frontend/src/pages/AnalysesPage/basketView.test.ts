import { describe, expect, it } from "vitest";

import { aloneRows, liftText, pairRows } from "./basketView";

describe("aloneRows", () => {
  it("shows the share bought alone on a 0-100 scale with the counts under it", () => {
    const [row] = aloneRows([{ subcategory: "Îngrijire față", receipts: 83181, single_receipts: 41082, alone_pct: 49.4 }]);
    expect(row).toMatchObject({ widthPct: 49.4, valueText: "49,4%", sublabel: "41.082 bonuri doar cu ea, din 83.181" });
  });
});

describe("pairRows", () => {
  it("joins the two products and compares the pair with chance", () => {
    const rows = pairRows([
      { a: "Spray SPF50", b: "Lapte după plajă", together: 35, expected: 14.5, lift: 2.418 },
      { a: "X", b: "Y", together: 40, expected: 33.1, lift: 1.209 },
    ]);
    expect(rows[0]).toMatchObject({
      label: "Spray SPF50 + Lapte după plajă",
      valueText: "de 2,4 ori mai des",
      sublabel: "35 bonuri împreună; fără legătură ar fi fost ~15",
      widthPct: 100,
    });
    expect(rows[1].widthPct).toBeCloseTo(50, 0);
  });

  it("writes the lift in words", () => {
    expect(liftText(1.985)).toBe("de 2,0 ori mai des");
  });
});
