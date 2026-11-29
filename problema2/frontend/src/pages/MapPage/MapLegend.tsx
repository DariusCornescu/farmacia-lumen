import type { LegendStep, Measure } from "../../api/types";
import { formatMeasureShort, measureLabel } from "../../lib/measure";
import styles from "./MapLegend.module.css";

interface Props {
  measure: Measure;
  steps: LegendStep[];
}

const TARGET_STEPS = [
  { status: "met", label: "peste 100%" },
  { status: "near", label: "90–100%" },
  { status: "below", label: "sub 90%" },
] as const;

function Swatch({ color, label }: { color: string; label: string }) {
  return (
    <li>
      <span className={styles.swatch} style={{ background: color }} aria-hidden="true" />
      {label}
    </li>
  );
}

/** Explains the county colors for the current measure and the two kinds of store points. */
export function MapLegend({ measure, steps }: Props) {
  return (
    <div className={styles.legend}>
      <p className={styles.title}>{measureLabel(measure)} pe județ</p>
      <ul className={styles.items}>
        {measure === "target"
          ? TARGET_STEPS.map((step) => (
              <Swatch key={step.status} color={`var(--map-target-${step.status})`} label={step.label} />
            ))
          : steps.map((step) => (
              <Swatch
                key={step.bucket}
                color={`var(--map-${measure}-${step.bucket})`}
                label={
                  step.min === step.max
                    ? formatMeasureShort(measure, step.min)
                    : `${formatMeasureShort(measure, step.min)} – ${formatMeasureShort(measure, step.max)}`
                }
              />
            ))}
        <Swatch color="var(--map-empty)" label="fără farmacii sau fără date" />
      </ul>
      <ul className={styles.items}>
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
