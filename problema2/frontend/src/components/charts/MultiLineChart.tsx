import { useState } from "react";

import { monthTicks } from "../../lib/chartFormat";
import { ChartFrame, useChartFrame, type ChartSize } from "./ChartFrame";
import frame from "./ChartFrame.module.css";
import { lineDomain } from "./LineChart";
import styles from "./MultiLineChart.module.css";

export interface LineSeries {
  key: string;
  label: string;
  /** One value per month, in the order of `months`; null breaks the line. */
  values: (number | null)[];
}

interface Props {
  series: LineSeries[];
  months: string[];
  /** Axis labels and the hover readout. */
  format: (value: number) => string;
  /** How a month is named in the readout, e.g. "aug. 2026". */
  monthName: (month: string) => string;
  label: string;
  size?: ChartSize;
  /** Months to mark with a dashed line and a number, e.g. holidays; listed by the caller. */
  markers?: { month: string; number: number }[];
}

const MARGIN = { top: 18, right: 14, bottom: 40, left: 44 };
const GRID_LINES = 4;

/** Round values for the horizontal grid lines inside the domain. */
export function gridValues(min: number, max: number, count = GRID_LINES): number[] {
  const raw = (max - min) / count;
  if (raw <= 0) return [min];
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw;
  const values = [];
  for (let value = Math.ceil(min / step) * step; value <= max + 1e-9; value += step) values.push(Number(value.toFixed(6)));
  return values;
}

/** Several lines over the same months, one per series, with a legend and a readout for the hovered month. */
export function MultiLineChart({ series, months, format, monthName, label, size = "card", markers = [] }: Props) {
  const [hovered, setHovered] = useState<number | null>(null);
  const chartFrame = useChartFrame(size, months.length);
  const { width, height, font } = chartFrame.layout;
  const innerHeight = height - MARGIN.top - MARGIN.bottom;
  const baseline = MARGIN.top + innerHeight;
  const slot = (width - MARGIN.left - MARGIN.right) / Math.max(months.length, 1);
  const ticks = monthTicks(months);

  const all = series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  const domain = lineDomain(all);
  const y = (value: number) => baseline - ((value - domain.min) / (domain.max - domain.min)) * innerHeight;
  const centerOf = (index: number) => MARGIN.left + slot * (index + 0.5);

  const pathOf = (values: (number | null)[]) => {
    let d = "";
    let drawing = false;
    values.forEach((value, index) => {
      if (value === null) {
        drawing = false;
        return;
      }
      d += `${drawing ? "L" : "M"}${centerOf(index)},${y(value)}`;
      drawing = true;
    });
    return d;
  };

  const describe = (index: number) =>
    `${monthName(months[index])}: ` +
    series.map((s) => `${s.label} ${s.values[index] === null ? "—" : format(s.values[index] as number)}`).join(" · ");
  const readout =
    hovered !== null && hovered < months.length ? { text: describe(hovered), x: centerOf(hovered) } : null;

  return (
    <div className={styles.wrapper}>
      <ChartFrame frame={chartFrame} label={label} readout={readout}>
        {gridValues(domain.min, domain.max).map((value) => (
          <g key={value}>
            <line className={styles.grid} x1={MARGIN.left} x2={width - MARGIN.right} y1={y(value)} y2={y(value)} />
            <text className={styles.gridLabel} x={MARGIN.left - 6} y={y(value) + 4} style={{ fontSize: font - 1 }}>
              {format(value)}
            </text>
          </g>
        ))}
        <line className={frame.baseline} x1={MARGIN.left} x2={width - MARGIN.right} y1={baseline} y2={baseline} />

        {markers.map((marker, index) => {
          const position = months.indexOf(marker.month);
          if (position < 0) return null;
          // Two markers in one month sit side by side.
          const sameMonthBefore = markers.slice(0, index).filter((other) => other.month === marker.month).length;
          const x = centerOf(position) + sameMonthBefore * 14;
          return (
            <g key={`${marker.month}-${marker.number}`} className={styles.marker}>
              <line x1={x} x2={x} y1={MARGIN.top} y2={baseline} />
              <circle cx={x} cy={MARGIN.top} r={7} />
              <text x={x} y={MARGIN.top + 4} style={{ fontSize: font - 1 }}>
                {marker.number}
              </text>
            </g>
          );
        })}

        {series.map((s, index) => (
          <path key={s.key} className={styles.line} data-series={index % 6} d={pathOf(s.values)} />
        ))}

        {months.map((month, index) => {
          const center = centerOf(index);
          return (
            <g
              key={month}
              className={frame.column}
              onMouseEnter={() => setHovered(index)}
              onMouseLeave={() => setHovered(null)}
            >
              <title>{describe(index)}</title>
              <rect className={frame.hit} x={center - slot / 2} y={0} width={slot} height={height} />
              {hovered === index && (
                <line className={styles.cursor} x1={center} x2={center} y1={MARGIN.top} y2={baseline} />
              )}
              {hovered === index &&
                series.map((s, seriesIndex) =>
                  s.values[index] === null ? null : (
                    <circle
                      key={s.key}
                      className={styles.point}
                      data-series={seriesIndex % 6}
                      cx={center}
                      cy={y(s.values[index] as number)}
                      r={4}
                    />
                  ),
                )}
              <text className={frame.tick} x={center} y={baseline + font + 5} style={{ fontSize: font }}>
                {ticks[index].label}
              </text>
              {ticks[index].year && (
                <text className={frame.tickNote} x={center} y={baseline + 2 * font + 9} style={{ fontSize: font - 1 }}>
                  {ticks[index].year}
                </text>
              )}
            </g>
          );
        })}
      </ChartFrame>
      <ul className={styles.legend} aria-label="Legendă">
        {series.map((s, index) => (
          <li key={s.key}>
            <span className={styles.swatch} data-series={index % 6} aria-hidden="true" />
            {s.label}
          </li>
        ))}
      </ul>
    </div>
  );
}
