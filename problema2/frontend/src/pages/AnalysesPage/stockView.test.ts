import { describe, expect, it } from "vitest";

import { formatDays, parsePage, parseStatuses, shortMonthName, statusesParam, toggleStatus } from "./stockView";

describe("statuses in the URL", () => {
  it("reads the picked statuses in a fixed order and falls back to all of them", () => {
    expect(parseStatuses("putin,lipsa")).toEqual(["lipsa", "putin"]);
    expect(parseStatuses(null)).toEqual(["lipsa", "putin", "bine", "mult"]);
    expect(parseStatuses("nimic")).toEqual(["lipsa", "putin", "bine", "mult"]);
  });

  it("leaves the address short when every status is picked", () => {
    expect(statusesParam(["lipsa", "putin", "bine", "mult"])).toBeNull();
    expect(statusesParam(["mult", "lipsa"])).toBe("lipsa,mult");
  });

  it("toggles a status but never empties the list", () => {
    expect(toggleStatus(["lipsa"], "putin")).toEqual(["lipsa", "putin"]);
    expect(toggleStatus(["lipsa", "putin"], "lipsa")).toEqual(["putin"]);
    expect(toggleStatus(["lipsa"], "lipsa")).toEqual(["lipsa"]);
  });
});

describe("page and figures", () => {
  it("reads only positive whole page numbers", () => {
    expect(parsePage("3")).toBe(3);
    expect(parsePage("0")).toBe(1);
    expect(parsePage("abc")).toBe(1);
    expect(parsePage(null)).toBe(1);
  });

  it("writes days with one decimal and a dash when unknown", () => {
    expect(formatDays(14.1)).toBe("14,1");
    expect(formatDays(null)).toBe("—");
  });

  it("names the month of the seasonal demand", () => {
    expect(shortMonthName("2026-11")).toBe("nov.");
  });
});
