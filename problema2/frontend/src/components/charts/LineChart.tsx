import { useState } from "react";

import type { Bar } from "./BarChart";
import { ChartFrame, useChartFrame, type ChartSize } from "./ChartFrame";
import frame from "./ChartFrame.module.css";
import styles from "./LineChart.module.css";

/** One month on the line; the same shape as a bar, without tone or marker. */
export type LinePoint = Pick<Bar, "key" | "tick" | "tickNote" | "title" | "value">;

interface Props {
  points: LinePoint[];
  /** Text written above each point, also used for the axis start. */
  format: (value: number) => string;
  label: string;
  size?: ChartSize;
}

const MARGIN = { top: 28, right: 14, bottom: 40, left: 14 };
const CROWDED = 12;
const LABEL_GAP = 10; // distance from a point to its value, above or below

/**
 * Whether a value is written under its point instead of above: at a dip (no higher than its
 * neighbors and lower than at least one), where the line comes down into the point from both
 * sides and would run through a label placed above it.
 */
export function labelBelow(values: (number | null)[], index: number): boolean {
  const value = values[index];
  if (value === null) return false;
  const neighbors = [values[index - 1], values[index + 1]].filter((v): v is number => v != null);
  return neighbors.length > 0 && neighbors.every((v) => value <= v) && neighbors.some((v) => value < v);
}

/**
 * Value range of the vertical axis. It starts a little under the smallest value, at a round number,
 * instead of at zero, so a change of a few points stays visible.
 */
export function lineDomain(values: number[]): { min: number; max: number } {
  if (values.length === 0) return { min: 0, max: 1 };
  const low = Math.min(...values);
  const high = Math.max(...values);
  const spread = high - low || Math.abs(high) * 0.1 || 1;
  const step = 10 ** Math.floor(Math.log10(spread));
  const min = Math.floor((low - spread * 0.5) / step) * step;
  return { min: low >= 0 ? Math.max(min, 0) : min, max: high + spread * 0.3 };
}

/** A line through the monthly values, for measures where only the change matters (margin, average receipt). */
export function LineChart({ points, format, label, size = "card" }: Props) {
  const [hovered, setHovered] = useState<number | null>(null);
  const chartFrame = useChartFrame(size, points.length);
  const { width, height, font, smallFont } = chartFrame.layout;
  const innerHeight = height - MARGIN.top - MARGIN.bottom;
  const baseline = MARGIN.top + innerHeight;
  const slot = (width - MARGIN.left - MARGIN.right) / Math.max(points.length, 1);
  const labelFont = points.length > CROWDED && !chartFrame.layout.scrolls ? smallFont : font;

  const values = points.map((point) => point.value);
  const domain = lineDomain(values.filter((value): value is number => value !== null));
  const y = (value: number) => baseline - ((value - domain.min) / (domain.max - domain.min)) * innerHeight;
  const centerOf = (index: number) => MARGIN.left + slot * (index + 0.5);
  // Above the point, or under it at a dip; the font size is added so the text clears the point.
  const labelY = (value: number | null, below: boolean) => {
    if (value === null) return baseline - LABEL_GAP;
    return below ? y(value) + LABEL_GAP + labelFont : y(value) - LABEL_GAP;
  };
  const readout = hovered !== null && points[hovered] ? { text: points[hovered].title, x: centerOf(hovered) } : null;

  // A missing month breaks the line instead of being drawn as zero.
  const segments: string[] = [];
  let current = "";
  points.forEach((point, index) => {
    if (point.value === null) {
      if (current) segments.push(current);
      current = "";
      return;
    }
    current += `${current ? "L" : "M"}${centerOf(index)},${y(point.value)}`;
  });
  if (current) segments.push(current);

  return (
    <ChartFrame frame={chartFrame} label={label} readout={readout}>
      <line className={frame.baseline} x1={MARGIN.left} x2={width - MARGIN.right} y1={baseline} y2={baseline} />
      <text className={styles.axisStart} x={MARGIN.left} y={baseline - 5} style={{ fontSize: font - 1 }}>
        axa pornește de la {format(domain.min)}
      </text>
      {segments.map((d) => (
        <path key={d} className={styles.line} d={d} />
      ))}

      {points.map((point, index) => {
        const center = centerOf(index);
        return (
          <g
            key={point.key}
            className={frame.column}
            data-faded={hovered !== null && hovered !== index}
            onMouseEnter={() => setHovered(index)}
            onMouseLeave={() => setHovered(null)}
          >
            <title>{point.title}</title>
            <rect className={frame.hit} x={center - slot / 2} y={0} width={slot} height={height} />
            {point.value !== null && <circle className={styles.point} cx={center} cy={y(point.value)} r={size === "modal" ? 5 : 4} />}
            <text
              className={frame.value}
              x={center}
              y={labelY(point.value, labelBelow(values, index))}
              style={{ fontSize: labelFont }}
            >
              {point.value === null ? "—" : format(point.value)}
            </text>
            <text className={frame.tick} x={center} y={baseline + font + 5} style={{ fontSize: font }}>
              {point.tick}
            </text>
            {point.tickNote && (
              <text className={frame.tickNote} x={center} y={baseline + 2 * font + 9} style={{ fontSize: font - 1 }}>
                {point.tickNote}
              </text>
            )}
          </g>
        );
      })}
    </ChartFrame>
  );
}
