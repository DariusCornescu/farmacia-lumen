/** Presentation helpers for the promotions section. The figures themselves come from the API. */
import type { CampaignResult, MeasureChange } from "../../api/types";
import { formatFixed } from "../../lib/chartFormat";
import { formatInt } from "../../lib/format";

export type Direction = "up" | "down" | "flat";

const FLAT_PCT = 2; // changes this small count as no change

export function direction(change: MeasureChange): Direction {
  const value = change.change_pct;
  if (value === null || Math.abs(value) < FLAT_PCT) return "flat";
  return value > 0 ? "up" : "down";
}

/** "+34.469 lei", "−32.602 lei": what the campaign added or lost against ordinary weeks. */
export function extraLei(change: MeasureChange): string {
  const extra = Math.round(change.actual - change.expected);
  const sign = extra > 0 ? "+" : extra < 0 ? "−" : "";
  return `${sign}${formatInt(Math.abs(extra))} lei`;
}

/** The answer in words: did sales grow, and did profit grow with them? */
export function verdict(campaign: CampaignResult): string {
  const sales = direction(campaign.units);
  const profit = direction(campaign.profit);
  const salesText = { up: "vinde mai mult", down: "vinde mai puțin", flat: "vinde la fel" }[sales];
  const profitText = { up: "câștigă mai mult", down: "câștigă mai puțin", flat: "câștigă la fel" }[profit];
  return `${salesText}, ${profitText}`;
}

/** "−15%", "−20 lei", "2+1". */
export function offerText(campaign: CampaignResult): string {
  if (campaign.kind === "procent") return `−${formatFixed(campaign.value, 0)}%`;
  if (campaign.kind === "suma") return `−${formatFixed(campaign.value, 0)} lei`;
  return campaign.kind;
}
