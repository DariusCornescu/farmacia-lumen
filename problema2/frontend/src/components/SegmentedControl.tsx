import styles from "./SegmentedControl.module.css";

interface Option<T extends string | number> {
  value: T;
  label: string;
}

interface Props<T extends string | number> {
  label: string;
  options: Option<T>[];
  value: T;
  onChange: (value: T) => void;
}

/** A small set of mutually exclusive choices shown side by side. */
export function SegmentedControl<T extends string | number>({ label, options, value, onChange }: Props<T>) {
  return (
    <div className={styles.options} role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={styles.option}
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
