/** Presentation helpers for the season section. The figures themselves come from the API. */
import type { EventUplift } from "../../api/types";

export type EventSide = "before" | "after";

/** Largest change in either direction, so above and below ordinary weeks share one color scale. */
export function largestChange(events: EventUplift[], side: EventSide): number {
  return Math.max(0, ...events.flatMap((event) => event[side].map((value) => Math.abs(value ?? 0))));
}

/** "Total" for the first column, the category names for the rest. */
export function columnLabels(columns: string[]): string[] {
  return columns.map((column) => (column === "total" ? "Total" : column));
}

/** "25.12.2025 · în campanie: Crăciun: -20 lei la tensiometre" */
export function eventNote(event: EventUplift, formatDate: (iso: string) => string): string {
  const campaigns = event.offers.length > 0 ? ` · în campanie: ${event.offers.join(", ")}` : "";
  return `${formatDate(event.date)}${campaigns}`;
}

/** Numbers for the month markers, in date order: 1 for the first event of the period. */
export function markerNumbers(events: EventUplift[]): { month: string; number: number }[] {
  return events.map((event, index) => ({ month: event.date.slice(0, 7), number: index + 1 }));
}
