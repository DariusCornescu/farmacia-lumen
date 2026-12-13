import { describe, expect, it } from "vitest";

import { cardStoreRows, enrolmentSummary, inactiveRows } from "./activityView";

describe("inactiveRows", () => {
  it("labels age groups and marks a county whose stores closed", () => {
    const [age, unknown] = inactiveRows(
      [
        { label: "18–24", inactive: 321, members: 906, inactive_pct: 35.4 },
        { label: "necunoscut", inactive: 337, members: 1079, inactive_pct: 31.2 },
      ],
      true,
    );
    expect(age).toMatchObject({ label: "18–24 ani", valueText: "35,4%", widthPct: 35.4, sublabel: "321 din 906" });
    expect(unknown.label).toBe("vârstă necunoscută");

    const [hunedoara] = inactiveRows(
      [{ label: "Hunedoara", inactive: 638, members: 638, inactive_pct: 100, note: "farmacia din județ s-a închis" }],
      false,
    );
    expect(hunedoara).toMatchObject({ tone: "near", sublabel: "638 din 638 · farmacia din județ s-a închis" });
  });
});

describe("card and enrolments", () => {
  it("shows the card share of each store", () => {
    const [row] = cardStoreRows([{ store: { slug: "deva", name: "Deva" }, receipts: 1000, receipts_pct: 41.2 }]);
    expect(row).toMatchObject({ label: "Deva", valueText: "41,2%", widthPct: 41.2 });
  });

  it("compares the enrolments with the same months a year earlier when available", () => {
    expect(enrolmentSummary(3200, 2500, "+28,0%", 6)).toBe(
      "3.200 membri noi, față de 2.500 în aceleași luni de anul trecut (+28,0%)",
    );
    expect(enrolmentSummary(8751, null, "—", 18)).toBe("8.751 membri noi în ultimele 18 luni");
  });
});
