import { useState } from "react";
import { Clock } from "lucide-react";
import { nowInZone } from "../../lib/dates";
import { useSettings } from "../settings/useSettings";
import styles from "./RoutineRow.module.css";

interface Props {
  name: string;
  isCurrentDay: boolean;
  initialTime: string | null;
  disabled?: boolean;
  onLog: (time: string) => void;
}

export function TimeLogButton({ name, isCurrentDay, initialTime, disabled = false, onLog }: Props) {
  const { data: settings } = useSettings();
  const [time, setTime] = useState(initialTime?.slice(0, 5) ?? "");

  if (isCurrentDay) {
    return (
      <button
        type="button"
        className={styles.action}
        aria-label={`Log now (${name})`}
        disabled={disabled || !settings}
        onClick={() => settings && onLog(nowInZone(settings.timezone))}
      >
        <Clock size={16} aria-hidden="true" /> Log now
      </button>
    );
  }
  return (
    <div className={styles.timeInput}>
      <input type="time" aria-label={`Logged time (${name})`} value={time} onChange={(e) => setTime(e.target.value)} />
      <button
        type="button"
        className={styles.action}
        aria-label={`Save time (${name})`}
        disabled={disabled || !time}
        onClick={() => onLog(time)}
      >
        Save
      </button>
    </div>
  );
}
