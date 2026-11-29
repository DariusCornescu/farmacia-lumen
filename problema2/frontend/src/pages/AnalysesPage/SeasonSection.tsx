import { useState } from "react";

import { useAnalysis } from "../../api/hooks";
import type { SeasonAnalysis } from "../../api/types";
import { MultiLineChart } from "../../components/charts/MultiLineChart";
import { DataCard } from "../../components/DataCard";
import { HeatTable } from "../../components/HeatTable";
import { gapTint } from "../../components/heatTint";
import { SegmentedControl } from "../../components/SegmentedControl";
import { formatScaled, pickScale, unitLabel } from "../../lib/chartFormat";
import { formatDate, formatDelta, formatMonth, formatMonthRange } from "../../lib/format";
import type { ResolvedScope } from "../../state/useScope";
import styles from "./AnalysesPage.module.css";
import { columnLabels, eventNote, largestChange, markerNumbers, type EventSide } from "./seasonView";

interface Props {
  resolved: ResolvedScope;
  months: number;
}

const SIDES: { value: EventSide; label: string }[] = [
  { value: "before", label: "2 săpt. înainte" },
  { value: "after", label: "2 săpt. după" },
];

/** Season: revenue per category month by month, and sales around holidays and the start of school. */
export function SeasonSection({ resolved, months }: Props) {
  const query = useAnalysis<SeasonAnalysis>("season", resolved.scope, months);
  const [side, setSide] = useState<EventSide>("after");
  const data = query.data;
  const largest = data ? Math.max(0, ...data.revenue.flatMap((series) => series.values.map((v) => v ?? 0))) : 0;
  const scale = pickScale(largest, data?.months.length ?? 0);

  return (
    <>
      <p className={styles.question}>
        Cum se mută vânzările între categorii de la o lună la alta, și cât aduc în plus sărbătorile și începutul școlii?
      </p>
      <DataCard
        title="Venit pe categorie, pe lună"
        subtitle={data ? `${unitLabel(scale, "lei")}, ${formatMonthRange(data.months)}.` : undefined}
        query={query}
      >
        {(loaded) => {
          const numbers = markerNumbers(loaded.events);
          return (
            <>
              <MultiLineChart
                series={loaded.revenue.map((series) => ({
                  key: series.category.slug,
                  label: series.category.name,
                  values: series.values,
                }))}
                months={loaded.months}
                format={(value) => formatScaled(value, scale)}
                monthName={formatMonth}
                label="Venit pe categorie, pe lună"
                markers={numbers}
              />
              {loaded.events.length > 0 && (
                <ol className={styles.markerList}>
                  {loaded.events.map((event) => (
                    <li key={event.name}>
                      {event.name} <span className={styles.unit}>{formatDate(event.date)}</span>
                    </li>
                  ))}
                </ol>
              )}
            </>
          );
        }}
      </DataCard>
      <DataCard
        title="Sărbătorile și începutul școlii"
        subtitle={
          data
            ? `Vânzările din cele ${data.window_days / 7} săptămâni dinainte sau de după, față de aceleași zile ale săptămânii din săptămânile obișnuite din jur.`
            : undefined
        }
        query={query}
        controls={<SegmentedControl label="Fereastra" options={SIDES} value={side} onChange={setSide} />}
      >
        {(loaded) =>
          loaded.events.length === 0 ? (
            <p className={styles.empty}>Nicio sărbătoare nu cade în perioada aleasă.</p>
          ) : (
            <HeatTable
              caption="Vânzările în jurul fiecărui eveniment, față de săptămânile obișnuite"
              rowHeader="Eveniment"
              columns={columnLabels(loaded.columns)}
              rows={loaded.events.map((event) => ({
                key: event.name,
                label: (
                  <>
                    {event.name}
                    <span className={styles.unit}>{eventNote(event, formatDate)}</span>
                  </>
                ),
                cells: event[side],
              }))}
              largest={largestChange(loaded.events, side)}
              format={formatDelta}
              tint={gapTint}
            />
          )
        }
      </DataCard>
    </>
  );
}
