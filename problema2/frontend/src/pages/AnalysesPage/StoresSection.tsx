import type { UseQueryResult } from "@tanstack/react-query";

import { useAnalysis } from "../../api/hooks";
import type { StoreProductivity } from "../../api/types";
import { BarList } from "../../components/charts/BarList";
import { DataCard } from "../../components/DataCard";
import { formatInt, formatMonthRange } from "../../lib/format";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import { axisMax, productivityRows, type Productivity } from "./storesView";

interface Props {
  resolved: ResolvedScope;
  months: number;
}

const TITLES: Record<Productivity, string> = {
  sqm: "Venit pe m², pe lună",
  staff: "Venit pe angajat, pe lună",
};

/** Stores: monthly revenue per square metre and per employee, against the network median. */
export function StoresSection({ resolved, months }: Props) {
  const query = useAnalysis<StoreProductivity>("stores", resolved.scope, months);
  return (
    <>
      <p className={styles.question}>Care farmacii vând cel mai mult față de suprafața și de oamenii pe care îi au?</p>
      <div className={styles.columns}>
        <ProductivityCard kind="sqm" query={query} />
        <ProductivityCard kind="staff" query={query} />
      </div>
    </>
  );
}

function ProductivityCard({ kind, query }: { kind: Productivity; query: UseQueryResult<StoreProductivity> }) {
  const data = query.data;
  const subtitle = data
    ? `Venitul din ${formatMonthRange(data.period.months)}, împărțit la lunile în care farmacia a fost deschisă.`
    : undefined;
  return (
    <DataCard title={TITLES[kind]} subtitle={subtitle} query={query}>
      {(loaded) => {
        const median = kind === "sqm" ? loaded.network_median_per_sqm : loaded.network_median_per_staff;
        const top = axisMax(loaded.rows, kind, median);
        const marker =
          median !== null && top > 0
            ? { atPct: (100 * median) / top, label: `linia verticală = mediana rețelei, ${formatInt(median)} lei` }
            : undefined;
        return <BarList rows={productivityRows(loaded.rows, kind, median, loaded.ranked_stores)} marker={marker} />;
      }}
    </DataCard>
  );
}
