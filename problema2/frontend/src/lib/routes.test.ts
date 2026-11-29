import { describe, expect, it } from "vitest";

import { COUNTRY, pagePath, parsePeriod, periodSearch, scopeFromParams } from "./routes";

describe("scopeFromParams", () => {
  it("reads the level from the route parameters", () => {
    expect(scopeFromParams({})).toEqual(COUNTRY);
    expect(scopeFromParams({ county: "cluj" })).toEqual({ level: "county", county: "cluj" });
    expect(scopeFromParams({ store: "deva" })).toEqual({ level: "store", store: "deva" });
  });
});

describe("pagePath", () => {
  it("gives every page and level its own address", () => {
    expect(pagePath("harta", COUNTRY)).toBe("/harta");
    expect(pagePath("grafice", { level: "county", county: "cluj" })).toBe("/grafice/judet/cluj");
    expect(pagePath("harta", { level: "store", store: "cluj-marasti" })).toBe("/harta/farmacie/cluj-marasti");
  });

  it("falls back to the county of the store on the customers page", () => {
    const countyOfStore = (store: string) => (store === "cluj-marasti" ? "cluj" : undefined);
    const store = { level: "store", store: "cluj-marasti" } as const;
    expect(pagePath("clienti", store, countyOfStore)).toBe("/clienti/judet/cluj");
    expect(pagePath("clienti", { level: "store", store: "necunoscut" }, countyOfStore)).toBe("/clienti");
  });

  it("keeps the section of the analyses page in the address", () => {
    expect(pagePath("analize", COUNTRY)).toBe("/analize/stoc");
    expect(pagePath("analize/stoc", { level: "county", county: "cluj" })).toBe("/analize/stoc/judet/cluj");
    expect(pagePath("analize/stoc", { level: "store", store: "titan" })).toBe("/analize/stoc/farmacie/titan");
    expect(pagePath("analize/farmacii", COUNTRY)).toBe("/analize/farmacii");
    expect(pagePath("analize/produse", COUNTRY)).toBe("/analize/produse");
    expect(pagePath("analize/cos", COUNTRY)).toBe("/analize/cos");
    expect(pagePath("analize/sezon", COUNTRY)).toBe("/analize/sezon");
    expect(pagePath("analize/promotii", COUNTRY)).toBe("/analize/promotii");
  });
});

describe("period in the URL", () => {
  it("accepts only the offered lengths", () => {
    expect(parsePeriod("3", [3, 6, 18], 6)).toBe(3);
    expect(parsePeriod("12", [3, 6, 18], 6)).toBe(6);
    expect(parsePeriod(null, [3, 6, 18], 6)).toBe(6);
  });

  it("keeps only the period when changing page", () => {
    expect(periodSearch("?luni=3&masura=profit")).toBe("?luni=3");
    expect(periodSearch("?masura=profit")).toBe("");
  });
});
