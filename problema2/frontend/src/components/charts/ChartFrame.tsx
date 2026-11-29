import { useLayoutEffect, useRef, type RefObject } from "react";

import { useElementWidth } from "../../lib/useElementWidth";
import styles from "./ChartFrame.module.css";

export type ChartSize = "card" | "modal";

const SIZES = {
  card: { width: 560, height: 250, font: 11, smallFont: 9.5 },
  modal: { width: 960, height: 430, font: 14, smallFont: 13 },
};
const MIN_COLUMN_PX = 40; // narrowest a month may get on a small screen before the chart scrolls instead

export interface FrameLayout {
  width: number;
  height: number;
  font: number;
  smallFont: number;
  /** True when the chart is wider than the screen and scrolls sideways. */
  scrolls: boolean;
}

/**
 * Drawing size of a chart with one column per month.
 * The chart is drawn at one unit per pixel, so text keeps its size on any screen: on a wide card it
 * gets wider, not taller. On a narrow one (a phone) it uses the small fonts, and when the months no
 * longer fit at a readable width, the chart gets wider than the screen and scrolls.
 */
export function frameLayout(size: ChartSize, available: number, columns: number): FrameLayout {
  const natural = SIZES[size];
  if (available <= 0) return { ...natural, scrolls: false };
  if (available >= natural.width) return { ...natural, width: available, scrolls: false };
  const width = Math.max(available, columns * MIN_COLUMN_PX);
  return { ...SIZES.card, width, scrolls: width > available };
}

export interface ChartFrameState {
  ref: RefObject<HTMLSpanElement | null>;
  layout: FrameLayout;
}

/** Measures the space a chart gets and picks its drawing size. */
export function useChartFrame(size: ChartSize, columns: number): ChartFrameState {
  const ref = useRef<HTMLSpanElement>(null);
  const available = useElementWidth(ref);
  return { ref, layout: frameLayout(size, available, columns) };
}

interface Props {
  frame: ChartFrameState;
  label: string;
  /** The full figure for the hovered column, written under the chart; `x` is the column center. */
  readout: { text: string; x: number } | null;
  children: React.ReactNode;
}

/** The SVG of a chart, its sideways scroll on small screens and the hover readout under it. */
export function ChartFrame({ frame, label, readout, children }: Props) {
  const { ref, layout } = frame;
  const scrollerRef = useRef<HTMLSpanElement>(null);

  // A scrolling chart opens on the most recent months, at its right end.
  useLayoutEffect(() => {
    const scroller = scrollerRef.current;
    if (scroller && layout.scrolls) scroller.scrollLeft = scroller.scrollWidth;
  }, [layout.scrolls, layout.width]);

  const readoutLeft = readout && !layout.scrolls ? Math.min(Math.max((100 * readout.x) / layout.width, 18), 82) : 50;

  return (
    <span className={styles.wrapper} ref={ref}>
      <span className={styles.scroller} ref={scrollerRef} data-scrolls={layout.scrolls}>
        <svg
          className={styles.chart}
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          style={layout.scrolls ? { width: layout.width } : undefined}
          role="img"
          aria-label={label}
        >
          {children}
        </svg>
      </span>
      {readout && (
        <span className={styles.readout} style={{ left: `${readoutLeft}%` }} aria-hidden="true">
          {readout.text}
        </span>
      )}
    </span>
  );
}
