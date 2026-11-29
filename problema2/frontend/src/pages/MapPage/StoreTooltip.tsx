import type { MapStore } from "../../api/types";
import { Sparkline } from "../../components/Sparkline";
import { formatDate, formatLei, formatMonth, formatPct } from "../../lib/format";
import { TARGET_LABEL } from "../../lib/measure";
import styles from "./StoreTooltip.module.css";

interface Props {
  store: MapStore;
  months: string[];
  left: number;
  top: number;
}

function statusNote(store: MapStore): string | null {
  if (store.status === "closed" && store.closed_on) return `Închisă pe ${formatDate(store.closed_on)}`;
  if (store.status === "new") return "Deschisă recent";
  return null;
}

/** Card shown next to a store point: name, city, period revenue, target and the 18-month trend. */
export function StoreTooltip({ store, months, left, top }: Props) {
  const note = statusNote(store);
  return (
    <div className={styles.tooltip} style={{ left, top }} role="tooltip">
      <p className={styles.name}>{store.name}</p>
      <p className={styles.city}>
        {store.city}
        {note && <span className={styles.note}> · {note}</span>}
      </p>
      <dl className={styles.figures}>
        <div>
          <dt>Venit</dt>
          <dd>{formatLei(store.revenue)}</dd>
        </div>
        <div>
          <dt>Din target</dt>
          <dd data-tone={store.target_status}>
            {formatPct(store.target_pct)}
            <span className={styles.status}> {TARGET_LABEL[store.target_status]}</span>
          </dd>
        </div>
      </dl>
      <Sparkline values={store.sparkline} label="Venit pe lună" width={208} height={40} />
      <p className={styles.axis}>
        <span>{formatMonth(months[0])}</span>
        <span>venit pe lună</span>
        <span>{formatMonth(months[months.length - 1])}</span>
      </p>
    </div>
  );
}
