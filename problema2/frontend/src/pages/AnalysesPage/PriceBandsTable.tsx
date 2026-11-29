import { useRef, useState } from "react";

import type { CategoryPrices, PriceBand } from "../../api/types";
import { formatFixed } from "../../lib/chartFormat";
import { formatDelta } from "../../lib/format";
import styles from "./PriceBandsTable.module.css";
import { bandStrength, bandTitle, largestBand, needsLightText } from "./productsView";

interface Props {
  bands: PriceBand[];
  rows: CategoryPrices[];
}

interface Active {
  row: number;
  band: number;
  left: number;
  top: number;
}

const TIP_WIDTH = 280;

const lei = (value: number) => formatFixed(value, 2);

/**
 * Products of each category per price band. A stronger tint means more products; hovering,
 * focusing or tapping a cell lists its products with their prices.
 */
export function PriceBandsTable({ bands, rows }: Props) {
  const wrapperRef = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState<Active | null>(null);
  const largest = largestBand(rows);

  const open = (row: number, band: number, cell: HTMLElement) => {
    const wrapper = wrapperRef.current;
    if (!wrapper) return;
    const box = wrapper.getBoundingClientRect();
    const rect = cell.getBoundingClientRect();
    const left = Math.min(Math.max(rect.left - box.left + rect.width / 2 - TIP_WIDTH / 2, 0), box.width - TIP_WIDTH);
    setActive({ row, band, left: Math.max(left, 0), top: rect.bottom - box.top + 6 });
  };

  const products = active ? rows[active.row].bands[active.band] : [];

  return (
    <div className={styles.wrapper} ref={wrapperRef} onMouseLeave={() => setActive(null)}>
      <div className={styles.scroll}>
        <table className={styles.table}>
          <caption className="visually-hidden">Câte produse are fiecare categorie în fiecare bandă de preț</caption>
          <thead>
            <tr>
              <th scope="col">Categorie</th>
              {bands.map((band) => (
                <th key={band.label} scope="col" className={styles.number}>
                  {band.label} lei
                </th>
              ))}
              <th scope="col" className={`${styles.number} ${styles.separated}`}>
                Produse
              </th>
              <th scope="col" className={styles.number}>
                Min
              </th>
              <th scope="col" className={styles.number}>
                Median
              </th>
              <th scope="col" className={styles.number}>
                Max
              </th>
              <th scope="col" className={styles.number}>
                Median față de mai 2025
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={row.category.slug}>
                <th scope="row">{row.category.name}</th>
                {row.bands.map((list, bandIndex) => {
                  const strength = bandStrength(list.length, largest);
                  if (list.length === 0) {
                    return (
                      <td key={bands[bandIndex].label} className={styles.empty}>
                        0
                      </td>
                    );
                  }
                  return (
                    <td key={bands[bandIndex].label} className={styles.cellBox}>
                      <button
                        type="button"
                        className={styles.cell}
                        data-light={needsLightText(strength)}
                        aria-expanded={active?.row === rowIndex && active.band === bandIndex}
                        aria-label={`${bandTitle(row.category.name, bands[bandIndex])}: ${list.length} produse`}
                        style={{
                          background: `color-mix(in srgb, var(--color-accent) ${strength}%, var(--color-surface))`,
                        }}
                        onMouseEnter={(event) => open(rowIndex, bandIndex, event.currentTarget)}
                        onFocus={(event) => open(rowIndex, bandIndex, event.currentTarget)}
                        onClick={(event) => open(rowIndex, bandIndex, event.currentTarget)}
                        onBlur={() => setActive(null)}
                      >
                        {list.length}
                      </button>
                    </td>
                  );
                })}
                <td className={`${styles.number} ${styles.separated}`}>{row.products}</td>
                <td className={styles.number}>{lei(row.min_price)}</td>
                <td className={styles.number}>{lei(row.median_price)}</td>
                <td className={styles.number}>{lei(row.max_price)}</td>
                <td className={styles.number}>{formatDelta(row.median_change_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {active && (
        <div className={styles.tip} style={{ left: active.left, top: active.top, width: TIP_WIDTH }} role="tooltip">
          <strong>{bandTitle(rows[active.row].category.name, bands[active.band])}</strong>
          <ul>
            {products.map((product) => (
              <li key={product.name}>
                <span>{product.name}</span>
                <span className={styles.price}>{lei(product.price)} lei</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
