import { describe, expect, it } from "vitest";

import type { EventUplift } from "../../api/types";
import { columnLabels, eventNote, largestChange, markerNumbers } from "./seasonView";

const event = (name: string, date: string, before: (number | null)[], after: (number | null)[], offers: string[] = []): EventUplift => ({
  name,
  date,
  kind: "sărbătoare",
  baseline_days: 49,
  offers,
  before,
  after,
});

const events = [
  event("Crăciun 2025", "2025-12-25", [17.5, -3.2], [5.3, 1.1], ["Crăciun: -20 lei la tensiometre"]),
  event("Anul Nou 2026", "2026-01-01", [16.1, null], [4.4, -22.0]),
];

describe("season helpers", () => {
  it("scales both directions to the largest change of the chosen window", () => {
    expect(largestChange(events, "before")).toBe(17.5);
    expect(largestChange(events, "after")).toBe(22);
  });

  it("names the total column", () => {
    expect(columnLabels(["total", "Suplimente"])).toEqual(["Total", "Suplimente"]);
  });

  it("notes the date and the campaigns running around the event", () => {
    const iso = (value: string) => value.split("-").reverse().join(".");
    expect(eventNote(events[0], iso)).toBe("25.12.2025 · în campanie: Crăciun: -20 lei la tensiometre");
    expect(eventNote(events[1], iso)).toBe("01.01.2026");
  });

  it("numbers the month markers in date order", () => {
    expect(markerNumbers(events)).toEqual([
      { month: "2025-12", number: 1 },
      { month: "2026-01", number: 2 },
    ]);
  });
});
