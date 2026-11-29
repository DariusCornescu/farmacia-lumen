import type { BarTone, ChartSize } from "./BarChart";
import styles from "./BarList.module.css";

export interface BarListRow {
  key: string;
  label: string;
  /** Smaller text under the label, e.g. the product category. */
  sublabel?: string;
  valueText: string;
  /** Bar length, 0-100. */
  widthPct: number;
  tone?: BarTone;
}

interface Props {
  rows: BarListRow[];
  size?: ChartSize;
  /** A vertical line across all bars, e.g. where 100% of target falls, with its caption. */
  marker?: { atPct: number; label: string };
}

/** Horizontal bars for ranked items with long names: one row per item, the value at the end. */
export function BarList({ rows, size = "card", marker }: Props) {
  // Without sublabels every row fits on one line: name, bar, value. Long lists stay short that way.
  const inline = rows.every((row) => !row.sublabel);
  return (
    <div className={styles.wrapper} data-size={size} data-inline={inline}>
      {marker && (
        <p className={styles.markerNote}>
          <span className={styles.markerSwatch} aria-hidden="true" /> {marker.label}
        </p>
      )}
      <ol className={styles.list}>
        {rows.map((row) => (
          <li key={row.key} className={styles.row}>
            <span className={styles.label}>
              {row.label}
              {row.sublabel && <span className={styles.sublabel}>{row.sublabel}</span>}
            </span>
            <span className={styles.track} aria-hidden="true">
              <span className={styles.bar} data-tone={row.tone ?? "accent"} style={{ width: `${row.widthPct}%` }} />
              {marker && <span className={styles.marker} style={{ left: `${marker.atPct}%` }} />}
            </span>
            <span className={styles.value}>{row.valueText}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
