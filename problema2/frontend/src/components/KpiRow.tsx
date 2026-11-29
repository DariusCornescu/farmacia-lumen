import type { ComparisonInfo, Kpis, TargetStatus } from "../api/types";
import { formatDelta, formatInt, formatLei, formatPct } from "../lib/format";
import { TARGET_LABEL } from "../lib/measure";
import styles from "./KpiRow.module.css";

interface CardProps {
  label: string;
  value: string;
  detail: React.ReactNode;
  tone?: TargetStatus;
}

function KpiCard({ label, value, detail, tone }: CardProps) {
  return (
    <article className={styles.card} data-tone={tone}>
      <h3 className={styles.label}>{label}</h3>
      <p className={styles.value}>{value}</p>
      <p className={styles.detail}>{detail}</p>
    </article>
  );
}

/** Change versus last year, with an arrow and words so it never relies on color alone. */
function Delta({ value, comparison, short }: { value: number | null; comparison: ComparisonInfo; short: boolean }) {
  if (!comparison.available || value === null) {
    if (short) return <span>fără comparație</span>;
    return <span>{comparison.reason === "full_range" ? "fără comparație la 18 luni" : "fără comparație"}</span>;
  }
  const direction = value > 0 ? "up" : value < 0 ? "down" : "flat";
  const arrow = { up: "▲", down: "▼", flat: "■" }[direction];
  return (
    <span className={styles.delta} data-direction={direction}>
      <span aria-hidden="true">{arrow}</span> {formatDelta(value)}
      {short ? <span className="visually-hidden"> față de anul trecut</span> : <span className={styles.muted}> față de anul trecut</span>}
    </span>
  );
}

function comparisonNote(comparison: ComparisonInfo, compact: boolean): string | null {
  if (comparison.reason === "no_history") {
    return "Fără comparație: nicio farmacie de aici nu era deschisă și anul trecut în aceste luni.";
  }
  if (comparison.reason === "full_range") {
    return compact ? "La 18 luni nu există comparație cu anul trecut. Alege 3 sau 6 luni ca să vezi evoluția." : null;
  }
  if (!comparison.available) return null;
  if (comparison.comparable_stores === comparison.total_stores) {
    return compact ? "Săgețile arată schimbarea față de aceleași luni de anul trecut." : null;
  }
  // Romanian counts from 20 up take "de" before the noun: "21 de farmacii".
  const total = `${comparison.total_stores}${comparison.total_stores % 100 >= 20 ? " de" : ""} farmacii`;
  const scope = `pe ${comparison.comparable_stores} din ${total}, cele deschise în ambii ani`;
  return compact
    ? `Săgețile arată schimbarea față de aceleași luni de anul trecut, ${scope}.`
    : `Comparația cu anul trecut se face ${scope}.`;
}

interface Props {
  kpis: Kpis;
  /** Two columns with smaller figures, for narrow panels. */
  compact?: boolean;
}

/** The four headline indicators: revenue, profit, target attainment and receipts. */
export function KpiRow({ kpis, compact = false }: Props) {
  const note = comparisonNote(kpis.comparison, compact);
  return (
    <section aria-label="Indicatori">
      <div className={styles.row} data-compact={compact}>
        <KpiCard
          label="Venit"
          value={formatLei(kpis.revenue.value)}
          detail={<Delta value={kpis.revenue.delta_pct} comparison={kpis.comparison} short={compact} />}
        />
        <KpiCard
          label="Profit"
          value={formatLei(kpis.profit.value)}
          detail={`marjă ${formatPct(kpis.profit.margin_pct)}`}
        />
        <KpiCard
          label="Realizare target"
          value={formatPct(kpis.target.attainment_pct)}
          detail={TARGET_LABEL[kpis.target.status]}
          tone={kpis.target.status}
        />
        <KpiCard
          label="Bonuri"
          value={formatInt(kpis.receipts.value)}
          detail={<Delta value={kpis.receipts.delta_pct} comparison={kpis.comparison} short={compact} />}
        />
      </div>
      {note && <p className={styles.note}>{note}</p>}
    </section>
  );
}
