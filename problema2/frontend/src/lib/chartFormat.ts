/** Short number formats for values written on bars, and month ticks for the time axis. */

const MONTH_TICKS = ["ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sep", "oct", "nov", "dec"];

export interface Scale {
  divisor: number;
  /** Unit to show once in the chart subtitle: "mil.", "mii" or "". */
  unit: string;
  decimals: number;
}

const MANY_BARS = 8;

/** Picks a unit so the numbers on the bars stay short. More bars leave room for fewer digits. */
export function pickScale(maxValue: number, barCount: number): Scale {
  const crowded = barCount > MANY_BARS;
  if (maxValue >= 1_000_000) return { divisor: 1_000_000, unit: "mil.", decimals: crowded ? 1 : 2 };
  if (maxValue >= 100_000) return { divisor: 1_000, unit: "mii", decimals: 0 };
  if (maxValue >= 10_000) return { divisor: 1_000, unit: "mii", decimals: 1 };
  return { divisor: 1, unit: "", decimals: 0 };
}

export function formatScaled(value: number, scale: Scale): string {
  return new Intl.NumberFormat("ro-RO", {
    minimumFractionDigits: scale.decimals,
    maximumFractionDigits: scale.decimals,
  }).format(value / scale.divisor);
}

/** A fixed number of decimals, used for percentages and the average receipt. */
export function formatFixed(value: number, decimals: number): string {
  return new Intl.NumberFormat("ro-RO", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

/** "mil. lei", "mii lei" or "lei"; "mii bonuri" or "bonuri". */
export function unitLabel(scale: Scale, noun: string): string {
  return scale.unit ? `${scale.unit} ${noun}` : noun;
}

export interface MonthTick {
  label: string;
  /** Year, shown under the first bar and under every January. */
  year: string | null;
}

export function monthTicks(months: string[]): MonthTick[] {
  return months.map((month, index) => {
    const number = Number(month.slice(5, 7));
    return { label: MONTH_TICKS[number - 1], year: index === 0 || number === 1 ? month.slice(0, 4) : null };
  });
}
