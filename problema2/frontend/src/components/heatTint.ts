/** Cell tints for heat tables: one hue for a size, two hues for a gap above or below a reference. */

const HEAT_MIN = 5;
const HEAT_RANGE = 43;

/**
 * How strongly to tint a table cell, as a percentage of the accent color.
 * Scaled to the largest value in the table and capped so the text stays readable.
 */
export function heatStrength(value: number | null, largest: number): number {
  if (value === null || largest <= 0) return 0;
  return Math.round(HEAT_MIN + HEAT_RANGE * Math.min(value / largest, 1));
}

/** Cell background for a share: a stronger accent tint means a larger share. */
export function shareTint(value: number | null, largest: number): string {
  return `color-mix(in srgb, var(--color-accent) ${heatStrength(value, largest)}%, var(--color-surface))`;
}

/** Cell background for a gap: one hue above the network, another below, stronger the larger the gap. */
export function gapTint(value: number | null, largest: number): string {
  if (value === null || value === 0) return "var(--color-surface)";
  const hue = value > 0 ? "var(--heat-above)" : "var(--heat-below)";
  return `color-mix(in srgb, ${hue} ${heatStrength(Math.abs(value), largest)}%, var(--color-surface))`;
}
