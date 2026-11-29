import type { LegendStep, Measure } from "../../api/types";
import { formatMeasureShort, measureLabel } from "../../lib/measure";
import styles from "./MapLegend.module.css";

interface Props {
  measure: Measure;
  steps: LegendStep[];
}

const TARGET_STEPS = [
  { status: "below", label: "sub 90%" },
  { status: "near", label: "90–100%" },
  { status: "met", label: "peste 100%" },
] as const;

/** Colors of the scale, lightest first. */
function bandColors(measure: Measure, steps: LegendStep[]): string[] {
  if (measure === "target") return TARGET_STEPS.map((step) => `var(--map-target-${step.status})`);
  return steps.map((step) => `var(--map-${measure}-${step.bucket})`);
}

/**
 * Labels under the scale. For amounts they sit at the boundaries, like ticks on a ruler:
 * where each step starts, then where the last one ends. For target, one label per color.
 */
function scaleLabels(measure: Measure, steps: LegendStep[]): string[] {
  if (measure === "target") return TARGET_STEPS.map((step) => step.label);
  if (steps.length === 0) return [];
  const starts = steps.map((step) => formatMeasureShort(measure, step.min));
  return [...starts, formatMeasureShort(measure, steps[steps.length - 1].max)];
}

/** One joined color scale, read left to right from less to more, plus the meaning of gray and of the points. */
export function MapLegend({ measure, steps }: Props) {
  const colors = bandColors(measure, steps);
  const labels = scaleLabels(measure, steps);
  return (
    <div className={styles.legend}>
      <div className={styles.scaleBlock}>
        <p className={styles.title}>
          {measureLabel(measure)} pe județ
          {measure !== "target" && <span className={styles.direction}> · de la mai puțin la mai mult</span>}
        </p>
        <div className={styles.scale} aria-hidden="true">
          {colors.map((color) => (
            <span key={color} className={styles.band} style={{ background: color }} />
          ))}
        </div>
        <ul className={styles.ticks} data-centered={measure === "target"}>
          {labels.map((label, index) => (
            <li key={`${index}-${label}`}>{label}</li>
          ))}
        </ul>
      </div>
      <ul className={styles.keys}>
        <li>
          <span className={styles.swatch} aria-hidden="true" />
          județ fără farmacii sau fără date
        </li>
        <li>
          <span className={styles.point} aria-hidden="true" />
          farmacie
        </li>
        <li>
          <span className={styles.point} data-closed="true" aria-hidden="true" />
          farmacie închisă
        </li>
      </ul>
    </div>
  );
}
