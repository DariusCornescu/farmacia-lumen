/** Romanian formatting for the numbers the API returns. No calculation happens here. */

const MONTHS = ["ian.", "feb.", "mar.", "apr.", "mai", "iun.", "iul.", "aug.", "sep.", "oct.", "nov.", "dec."];
const DASH = "–";

const integer = new Intl.NumberFormat("ro-RO", { maximumFractionDigits: 0 });
const oneDecimal = new Intl.NumberFormat("ro-RO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const twoDecimals = new Intl.NumberFormat("ro-RO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const EMPTY = "—";

export function formatInt(value: number | null | undefined): string {
  return value == null ? EMPTY : integer.format(value);
}

/** 47680504.42 -> "47,68 mil. lei"; 696637.6 -> "696.638 lei". */
export function formatLei(value: number | null | undefined): string {
  if (value == null) return EMPTY;
  if (Math.abs(value) >= 1_000_000) return `${twoDecimals.format(value / 1_000_000)} mil. lei`;
  return `${integer.format(value)} lei`;
}

export function formatPct(value: number | null | undefined): string {
  return value == null ? EMPTY : `${oneDecimal.format(value)}%`;
}

/** Signed change: 5.5 -> "+5,5%", -2 -> "−2,0%". */
export function formatDelta(value: number | null | undefined): string {
  if (value == null) return EMPTY;
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${oneDecimal.format(Math.abs(value))}%`;
}

function monthName(month: string): string {
  return MONTHS[Number(month.slice(5, 7)) - 1];
}

/** "2026-06-30" -> "30.06.2026". */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split("-");
  return `${day}.${month}.${year}`;
}

/** "2026-08" -> "aug. 2026". */
export function formatMonth(month: string): string {
  return `${monthName(month)} ${month.slice(0, 4)}`;
}

/** ["2026-08", "2026-09", "2026-10"] -> "aug. – oct. 2026"; across years both years are shown. */
export function formatMonthRange(months: string[]): string {
  if (months.length === 0) return EMPTY;
  const first = months[0];
  const last = months[months.length - 1];
  if (first === last) return formatMonth(first);
  const sameYear = first.slice(0, 4) === last.slice(0, 4);
  const start = sameYear ? monthName(first) : formatMonth(first);
  return `${start} ${DASH} ${formatMonth(last)}`;
}
