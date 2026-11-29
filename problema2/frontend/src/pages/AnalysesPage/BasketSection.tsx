import { useAnalysis } from "../../api/hooks";
import type { BasketAnalysis } from "../../api/types";
import { BarList } from "../../components/charts/BarList";
import { DataCard } from "../../components/DataCard";
import { formatInt, formatLei, formatMonthRange, formatPct } from "../../lib/format";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import { aloneRows, pairRows } from "./basketView";

interface Props {
  resolved: ResolvedScope;
  months: number;
}

/** Basket: how many receipts hold a single product, and which products share receipts more than chance. */
export function BasketSection({ resolved, months }: Props) {
  const query = useAnalysis<BasketAnalysis>("basket", resolved.scope, months);
  const data = query.data;
  const period = data ? formatMonthRange(data.period.months) : "";
  const narrowed = resolved.scope.level !== "country";

  return (
    <>
      <p className={styles.question}>Ce se cumpără singur, și ce produse ajung des pe același bon?</p>
      <div className={styles.columns}>
        <DataCard
          title="Bonuri cu un singur produs"
          subtitle={data ? `Din ${period}, fără bonurile care au doar retururi.` : undefined}
          query={query}
        >
          {(loaded) => (
            <>
              <dl className={styles.stats}>
                <div>
                  <dt>Bonuri cu un singur produs</dt>
                  <dd>{formatPct(loaded.receipts.single_pct)}</dd>
                  <dd className={styles.statNote}>
                    {formatInt(loaded.receipts.single)} din {formatInt(loaded.receipts.receipts)}
                  </dd>
                </div>
                <div>
                  <dt>Bon mediu cu un produs</dt>
                  <dd>{formatLei(loaded.receipts.avg_single)}</dd>
                  <dd className={styles.statNote}>cu mai multe: {formatLei(loaded.receipts.avg_multi)}</dd>
                </div>
              </dl>
              <h3 className={styles.listTitle}>Ce parte din bonurile fiecărei subcategorii n-au altceva pe ele</h3>
              <BarList rows={aloneRows(loaded.subcategories)} />
            </>
          )}
        </DataCard>
        <DataCard
          title="Ce se cumpără împreună"
          subtitle={
            data
              ? `${narrowed ? "Pe toată rețeaua: o farmacie are prea puține bonuri cu aceeași pereche. " : ""}` +
                `Din ${period}, perechile cu cel puțin ${data.pair_min_together} de bonuri comune.`
              : undefined
          }
          query={query}
        >
          {(loaded) =>
            loaded.pairs.length === 0 ? (
              <p className={styles.empty}>Nicio pereche nu apare destul de des în perioada aleasă.</p>
            ) : (
              <BarList rows={pairRows(loaded.pairs)} />
            )
          }
        </DataCard>
      </div>
    </>
  );
}
