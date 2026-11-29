import { formatPct } from "../../lib/format";
import { shareTint } from "./customersView";
import styles from "./HeatTable.module.css";

export interface HeatRow {
  key: string;
  /** Row header; a link when the row leads somewhere. */
  label: React.ReactNode;
  /** Percentages, one per column. */
  cells: (number | null)[];
  /** Plain figure shown after the percentages, e.g. the number of members. */
  trailing?: string;
  onClick?: () => void;
}

interface Props {
  caption: string;
  rowHeader: string;
  columns: string[];
  rows: HeatRow[];
  trailingHeader?: string;
  /** The value that gets the strongest tint. */
  largest: number;
  /** How a cell is written; percentages by default. */
  format?: (value: number | null) => string;
  /** Cell background; a single-hue tint by default. */
  tint?: (value: number | null, largest: number) => string;
}

/** A table of percentages where a stronger tint means a larger share. Every cell also shows its number. */
export function HeatTable({
  caption,
  rowHeader,
  columns,
  rows,
  trailingHeader,
  largest,
  format = formatPct,
  tint = shareTint,
}: Props) {
  return (
    <div className={styles.scroll}>
      <table className={styles.table}>
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            <th scope="col">{rowHeader}</th>
            {columns.map((column) => (
              <th key={column} scope="col" className={styles.number}>
                {column}
              </th>
            ))}
            {trailingHeader && (
              <th scope="col" className={styles.number}>
                {trailingHeader}
              </th>
            )}
            {rows.some((row) => row.onClick) && <td />}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} onClick={row.onClick} data-clickable={row.onClick !== undefined}>
              <th scope="row">{row.label}</th>
              {row.cells.map((value, index) => (
                <td
                  key={columns[index]}
                  className={styles.heat}
                  style={{ background: tint(value, largest) }}
                >
                  {format(value)}
                </td>
              ))}
              {row.trailing !== undefined && <td className={styles.number}>{row.trailing}</td>}
              {row.onClick && (
                <td className={styles.go} aria-hidden="true">
                  ›
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
