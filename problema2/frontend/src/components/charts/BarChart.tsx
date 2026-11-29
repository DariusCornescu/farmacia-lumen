import { useState } from "react";

import styles from "./BarChart.module.css";
import { ChartFrame, useChartFrame, type ChartSize } from "./ChartFrame";
import frame from "./ChartFrame.module.css";

export type { ChartSize } from "./ChartFrame";
export type BarTone = "accent" | "profit" | "met" | "near" | "below";

export interface Bar {
  key: string;
  /** Short label under the bar, e.g. "aug". */
  tick: string;
  /** Second line under the tick, e.g. the year. */
  tickNote?: string | null;
  /** Full description shown on hover, e.g. "aug. 2026: 2.645.969 lei". */
  title: string;
  value: number | null;
  tone?: BarTone;
  /** A second value marked with a short line across the bar, e.g. the target. */
  marker?: number | null;
}

interface Props {
  bars: Bar[];
  /** Text written above each bar. */
  format: (value: number) => string;
  label: string;
  size?: ChartSize;
  /** A dashed horizontal line with a caption, e.g. the 100% target line. */
  reference?: { value: number; label: string };
}

const MARGIN = { top: 26, right: 10, bottom: 40, left: 10 };
const HEADROOM = 1.08;
const CROWDED = 12;

/** Vertical bars with the value written on each one. One bar per item, nothing hidden. */
export function BarChart({ bars, format, label, size = "card", reference }: Props) {
  const [hovered, setHovered] = useState<number | null>(null);
  const chartFrame = useChartFrame(size, bars.length);
  const { width, height, font, smallFont } = chartFrame.layout;
  const innerWidth = width - MARGIN.left - MARGIN.right;
  const innerHeight = height - MARGIN.top - MARGIN.bottom;
  const baseline = MARGIN.top + innerHeight;

  const highest = Math.max(
    0,
    ...bars.map((bar) => bar.value ?? 0),
    ...bars.map((bar) => bar.marker ?? 0),
    reference?.value ?? 0,
  );
  const top = highest > 0 ? highest * HEADROOM : 1;
  const slot = innerWidth / Math.max(bars.length, 1);
  const barWidth = Math.min(slot * 0.68, size === "modal" ? 84 : 58);
  const labelFont = bars.length > CROWDED && !chartFrame.layout.scrolls ? smallFont : font;
  const y = (value: number) => baseline - (Math.max(value, 0) / top) * innerHeight;
  const centerOf = (index: number) => MARGIN.left + slot * (index + 0.5);
  const readout = hovered !== null && bars[hovered] ? { text: bars[hovered].title, x: centerOf(hovered) } : null;

  return (
    <ChartFrame frame={chartFrame} label={label} readout={readout}>
      <line className={frame.baseline} x1={MARGIN.left} x2={width - MARGIN.right} y1={baseline} y2={baseline} />

      {reference && (
        <g>
          <line className={styles.reference} x1={MARGIN.left} x2={width - MARGIN.right} y1={y(reference.value)} y2={y(reference.value)} />
          <text className={styles.referenceLabel} x={width - MARGIN.right} y={y(reference.value) - 4} style={{ fontSize: font - 1 }}>
            {reference.label}
          </text>
        </g>
      )}

      {bars.map((bar, index) => {
        const center = centerOf(index);
        const barTop = bar.value === null ? baseline : y(bar.value);
        const labelY = Math.min(barTop, bar.marker != null ? y(bar.marker) : barTop) - 6;
        return (
          <g
            key={bar.key}
            className={frame.column}
            data-faded={hovered !== null && hovered !== index}
            onMouseEnter={() => setHovered(index)}
            onMouseLeave={() => setHovered(null)}
          >
            <title>{bar.title}</title>
            {/* The whole column answers the pointer, not just the bar. */}
            <rect className={frame.hit} x={center - slot / 2} y={0} width={slot} height={height} />
            {bar.value !== null && (
              <rect
                className={styles.bar}
                data-tone={bar.tone ?? "accent"}
                x={center - barWidth / 2}
                y={barTop}
                width={barWidth}
                height={Math.max(baseline - barTop, 1)}
                rx={3}
              />
            )}
            {bar.marker != null && (
              <line className={styles.marker} x1={center - barWidth / 2 - 3} x2={center + barWidth / 2 + 3} y1={y(bar.marker)} y2={y(bar.marker)} />
            )}
            <text className={frame.value} x={center} y={labelY} style={{ fontSize: labelFont }}>
              {bar.value === null ? "—" : format(bar.value)}
            </text>
            <text className={frame.tick} x={center} y={baseline + font + 5} style={{ fontSize: font }}>
              {bar.tick}
            </text>
            {bar.tickNote && (
              <text className={frame.tickNote} x={center} y={baseline + 2 * font + 9} style={{ fontSize: font - 1 }}>
                {bar.tickNote}
              </text>
            )}
          </g>
        );
      })}
    </ChartFrame>
  );
}
