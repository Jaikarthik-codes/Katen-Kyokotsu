import { useEffect, useState } from "react";
import { Play, Square } from "lucide-react";
import styles from "./RoutineRow.module.css";

function formatElapsed(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const mm = String(Math.floor(total / 60)).padStart(2, "0");
  const ss = String(total % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

interface Props {
  name: string;
  startedAt: string | null;
  disabled?: boolean;
  onStart: () => void;
  onStop: () => void;
}

export function TimerButton({ name, startedAt, disabled = false, onStart, onStop }: Props) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!startedAt) return;
    const tick = () => setNow(Date.now());
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [startedAt]);

  if (!startedAt) {
    return (
      <button type="button" className={styles.action} disabled={disabled} aria-label={`Start timer (${name})`} onClick={onStart}>
        <Play size={16} aria-hidden="true" /> Start
      </button>
    );
  }
  return (
    <button type="button" className={styles.action} disabled={disabled} aria-label={`Stop timer (${name})`} onClick={onStop}>
      <Square size={16} aria-hidden="true" />
      <span className={styles.clock}>{formatElapsed(now - Date.parse(startedAt))}</span>
    </button>
  );
}
