import { useCustomers } from "../../api/hooks";
import type { CardSplit, Enrollments, InactiveMembers } from "../../api/types";
import { BarChart, type Bar } from "../../components/charts/BarChart";
import { BarList } from "../../components/charts/BarList";
import { MultiLineChart } from "../../components/charts/MultiLineChart";
import { DataCard } from "../../components/DataCard";
import { formatFixed, formatScaled, monthTicks, pickScale } from "../../lib/chartFormat";
import { formatDate, formatDelta, formatInt, formatLei, formatMonth, formatMonthRange, formatPct } from "../../lib/format";
import styles from "./ActivityCards.module.css";
import { cardStoreRows, enrolmentSummary, inactiveRows } from "./activityView";

interface Filters {
  /** County slug, or null for the whole network. */
  county: string | null;
  months: number;
}

/** Members who have not bought anything in the last 90 days of the data. */
export function InactiveCard({ county }: { county: string | null }) {
  const query = useCustomers<InactiveMembers>("inactive", { county });
  return (
    <DataCard
      title="Membri inactivi"
      subtitle={
        query.data
          ? `Membri care au cumpărat cândva, dar nu și după ${formatDate(query.data.cutoff)} (ultimele ${query.data.inactive_days} de zile din date). Nu depinde de perioada aleasă.`
          : undefined
      }
      query={query}
    >
      {(data) => (
        <>
          <dl className={styles.stats}>
            <div>
              <dt>Inactivi</dt>
              <dd>{formatPct(data.inactive_pct)}</dd>
              <dd className={styles.note}>
                {formatInt(data.inactive)} din {formatInt(data.members_with_purchase)}
              </dd>
            </div>
            {data.inactive_pct_open_counties !== null && (
              <div>
                <dt>Fără {data.closed_counties.join(", ")}</dt>
                <dd>{formatPct(data.inactive_pct_open_counties)}</dd>
                <dd className={styles.note}>unde farmacia s-a închis</dd>
              </div>
            )}
            <div>
              <dt>Au venit o singură dată</dt>
              <dd>{formatInt(data.inactive_one_visit)}</dd>
              <dd className={styles.note}>dintre inactivi</dd>
            </div>
          </dl>
          <h3 className={styles.listTitle}>Pe grupe de vârstă</h3>
          <BarList rows={inactiveRows(data.by_age, true)} />
          {data.by_county.length > 0 && (
            <>
              <h3 className={styles.listTitle}>Pe județe</h3>
              <BarList rows={inactiveRows(data.by_county, false)} />
            </>
          )}
        </>
      )}
    </DataCard>
  );
}

/** Receipts and revenue with a loyalty card, month by month and store by store. */
export function CardSplitCard({ county, months }: Filters) {
  const query = useCustomers<CardSplit>("card-split", { county, months });
  return (
    <DataCard
      title="Bonuri cu card și fără"
      subtitle={query.data ? `Bonurile farmaciilor din ${county ? "județ" : "rețea"}, ${formatMonthRange(query.data.period.months)}.` : undefined}
      query={query}
    >
      {(data) => (
        <>
          <dl className={styles.stats}>
            <div>
              <dt>Bonuri cu card</dt>
              <dd>{formatPct(data.receipts_pct)}</dd>
              <dd className={styles.note}>din venit: {formatPct(data.revenue_pct)}</dd>
            </div>
            <div>
              <dt>Bon mediu cu card</dt>
              <dd>{formatLei(data.basket_card)}</dd>
              <dd className={styles.note}>fără card: {formatLei(data.basket_without)}</dd>
            </div>
          </dl>
          <MultiLineChart
            series={[
              { key: "receipts", label: "% din bonuri", values: data.monthly.map((m) => m.receipts_pct) },
              { key: "revenue", label: "% din venit", values: data.monthly.map((m) => m.revenue_pct) },
            ]}
            months={data.monthly.map((m) => m.month)}
            format={(value) => `${formatFixed(value, 1)}%`}
            monthName={formatMonth}
            label="Ponderea cu card, pe lună"
          />
          <h3 className={styles.listTitle}>Pe farmacii, de la cea cu cele mai puține carduri</h3>
          <BarList rows={cardStoreRows(data.by_store)} />
        </>
      )}
    </DataCard>
  );
}

/** New loyalty members per month, against the same months a year earlier. */
export function EnrollmentsCard({ county, months }: Filters) {
  const query = useCustomers<Enrollments>("enrollments", { county, months });
  return (
    <DataCard
      title="Înscrieri pe lună"
      subtitle={
        query.data
          ? enrolmentSummary(
              query.data.total,
              query.data.previous_total,
              formatDelta(query.data.change_pct),
              query.data.months.length,
            ) + "."
          : undefined
      }
      query={query}
    >
      {(data) => {
        const scale = pickScale(Math.max(0, ...data.values), data.values.length);
        const ticks = monthTicks(data.months);
        const bars: Bar[] = data.months.map((month, index) => ({
          key: month,
          tick: ticks[index].label,
          tickNote: ticks[index].year,
          value: data.values[index],
          title: `${formatMonth(month)}: ${formatInt(data.values[index])} membri noi`,
        }));
        return <BarChart bars={bars} format={(value) => formatScaled(value, scale)} label="Înscrieri pe lună" />;
      }}
    </DataCard>
  );
}
