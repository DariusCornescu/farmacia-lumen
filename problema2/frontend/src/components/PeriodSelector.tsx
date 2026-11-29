import type { PeriodInfo } from "../api/types";
import { formatMonthRange } from "../lib/format";
import styles from "./PeriodSelector.module.css";
import { SegmentedControl } from "./SegmentedControl";

interface Props {
  periods: PeriodInfo[];
  selected: PeriodInfo;
  onSelect: (length: number) => void;
}

function comparisonText(period: PeriodInfo): string {
  if (!period.comparison_months) return "fără comparație cu anul trecut";
  return `comparat cu ${formatMonthRange(period.comparison_months)}`;
}

/** Choice of 3, 6 or 18 months, with the exact months spelled out underneath. */
export function PeriodSelector({ periods, selected, onSelect }: Props) {
  const options = periods.map((period) => ({ value: period.length, label: `${period.length} luni` }));
  return (
    <div className={styles.wrapper}>
      <SegmentedControl label="Perioadă" options={options} value={selected.length} onChange={onSelect} />
      <p className={styles.caption} aria-live="polite">
        <strong>{formatMonthRange(selected.months)}</strong> · {comparisonText(selected)}
      </p>
    </div>
  );
}
