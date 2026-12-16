import { Minus, Plus } from "lucide-react";
import styles from "./RoutineRow.module.css";

interface Props {
  name: string;
  value: number;
  step?: number;
  disabled?: boolean;
  onChange: (value: number) => void;
}

export function Stepper({ name, value, step = 1, disabled = false, onChange }: Props) {
  return (
    <div className={styles.stepper}>
      <button
        type="button"
        className={styles.iconButton}
        aria-label={`One less (${name})`}
        disabled={disabled || value <= 0}
        onClick={() => onChange(Math.max(0, value - step))}
      >
        <Minus size={18} aria-hidden="true" />
      </button>
      <span className={styles.stepValue}>{value}</span>
      <button
        type="button"
        className={styles.iconButton}
        aria-label={`One more (${name})`}
        disabled={disabled}
        onClick={() => onChange(value + step)}
      >
        <Plus size={18} aria-hidden="true" />
      </button>
    </div>
  );
}
