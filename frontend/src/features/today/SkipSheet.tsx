import { useEffect } from "react";
import type { SkipReason } from "../../api/types";
import styles from "./RoutineRow.module.css";

const REASONS: { value: SkipReason; label: string }[] = [
  { value: "sick", label: "Sick" },
  { value: "travel", label: "Travel" },
  { value: "rest", label: "Rest" },
  { value: "other", label: "Other" },
];

interface Props {
  name: string;
  onPick: (reason: SkipReason) => void;
  onCancel: () => void;
}

export function SkipSheet({ name, onPick, onCancel }: Props) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onCancel]);

  return (
    <div className={styles.sheetBackdrop} onClick={onCancel}>
      <div
        className={styles.sheet}
        role="dialog"
        aria-modal="true"
        aria-label={`Skip ${name}`}
        onClick={(e) => e.stopPropagation()}
      >
        <p className={styles.sheetTitle}>Skip {name}: why?</p>
        <div className={styles.sheetReasons}>
          {REASONS.map((r) => (
            <button key={r.value} type="button" className={styles.action} onClick={() => onPick(r.value)}>
              {r.label}
            </button>
          ))}
        </div>
        <button type="button" className={styles.linkButton} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}
