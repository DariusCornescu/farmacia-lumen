import { useAnalysis } from "../../api/hooks";
import type { ProductsAnalysis } from "../../api/types";
import { BarList } from "../../components/charts/BarList";
import { MultiLineChart } from "../../components/charts/MultiLineChart";
import { DataCard } from "../../components/DataCard";
import { formatFixed } from "../../lib/chartFormat";
import { formatDate, formatMonth, formatMonthRange } from "../../lib/format";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import { PriceBandsTable } from "./PriceBandsTable";
import { profitRows } from "./productsView";

interface Props {
  resolved: ResolvedScope;
  months: number;
}

/** Products: shelf prices per category, then profit and monthly margin per category. */
export function ProductsSection({ resolved, months }: Props) {
  const query = useAnalysis<ProductsAnalysis>("products", resolved.scope, months);
  const data = query.data;
  const period = data ? formatMonthRange(data.period.months) : "";

  return (
    <>
      <p className={styles.question}>Cât costă produsele fiecărei categorii și cât rămâne profit din ce se vinde?</p>
      <DataCard
        title="Prețurile pe categorii"
        subtitle={
          data
            ? `Câte produse are fiecare categorie în fiecare bandă de preț (raft, fără TVA, la ${formatDate(data.prices_as_of)}). Prețurile sunt aceleași în toate farmaciile.`
            : undefined
        }
        query={query}
      >
        {(loaded) => <PriceBandsTable bands={loaded.bands} rows={loaded.prices} />}
      </DataCard>
      <div className={styles.columns}>
        <DataCard title="Profit pe categorie" subtitle={data ? `Profit net din ${period}.` : undefined} query={query}>
          {(loaded) => <BarList rows={profitRows(loaded.profit)} />}
        </DataCard>
        <DataCard title="Marja pe lună" subtitle="Profit ÷ venit, pe fiecare categorie." query={query}>
          {(loaded) => (
            <MultiLineChart
              series={loaded.margin.map((series) => ({
                key: series.category.slug,
                label: series.category.name,
                values: series.values,
              }))}
              months={loaded.months}
              format={(value) => `${formatFixed(value, 1)}%`}
              monthName={formatMonth}
              label="Marja pe lună, pe categorii"
            />
          )}
        </DataCard>
      </div>
    </>
  );
}
