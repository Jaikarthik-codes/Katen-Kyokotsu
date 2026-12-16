import styles from "./journal.module.css";

interface Props {
  legend: string;
  name: string;
  labels: readonly string[];
  value: number | null;
  onChange: (value: number) => void;
}

/** A 1–5 radio group; `labels[0]` is the label for 1. */
export function MoodPicker({ legend, name, labels, value, onChange }: Props) {
  return (
    <fieldset className={styles.group}>
      <legend className={styles.legend}>{legend}</legend>
      <div className={styles.options}>
        {labels.map((label, i) => (
          <label key={label} className={styles.option}>
            <input
              type="radio"
              className={styles.radio}
              name={name}
              checked={value === i + 1}
              onChange={() => onChange(i + 1)}
              aria-label={label}
            />
            <span className={styles.optionFace} aria-hidden="true">
              <strong>{i + 1}</strong>
              <small>{label}</small>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
