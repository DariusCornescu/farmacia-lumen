import styles from "./Sparkline.module.css";

interface Props {
  values: (number | null)[];
  label: string;
  width?: number;
  height?: number;
}

const PADDING = 2;

/** Splits the series into runs of consecutive months that have a value. */
function segments(values: (number | null)[]): { index: number; value: number }[][] {
  const runs: { index: number; value: number }[][] = [];
  let current: { index: number; value: number }[] = [];
  values.forEach((value, index) => {
    if (value === null) {
      if (current.length) runs.push(current);
      current = [];
    } else {
      current.push({ index, value });
    }
  });
  if (current.length) runs.push(current);
  return runs;
}

/** Tiny line chart of a monthly series. Months without a value leave a gap. */
export function Sparkline({ values, label, width = 96, height = 28 }: Props) {
  const known = values.filter((v): v is number => v !== null);
  if (known.length === 0) return <span className={styles.empty}>fără date</span>;

  const max = Math.max(...known);
  const min = Math.min(...known);
  const stepX = (width - 2 * PADDING) / Math.max(values.length - 1, 1);
  const x = (index: number) => PADDING + index * stepX;
  // Scaled between the lowest and highest month, so the shape of the trend is visible.
  const span = max - min;
  const y = (value: number) =>
    height - PADDING - (span > 0 ? ((value - min) / span) * (height - 2 * PADDING) : (height - 2 * PADDING) / 2);
  const runs = segments(values);
  const last = runs[runs.length - 1][runs[runs.length - 1].length - 1];

  return (
    <svg className={styles.spark} viewBox={`0 0 ${width} ${height}`} width={width} height={height} role="img" aria-label={label}>
      {runs.map((run) => (
        <polyline key={run[0].index} points={run.map((p) => `${x(p.index).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ")} />
      ))}
      <circle cx={x(last.index)} cy={y(last.value)} r="2" />
    </svg>
  );
}
