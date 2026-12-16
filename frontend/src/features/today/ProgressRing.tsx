import styles from "./TodayPage.module.css";

const R = 34;
const C = 2 * Math.PI * R;

export function ProgressRing({ percent }: { percent: number }) {
  const clamped = Math.min(100, Math.max(0, percent));
  return (
    <div className={styles.ring} role="img" aria-label={`${clamped}% complete`}>
      <svg viewBox="0 0 80 80" width="80" height="80" aria-hidden="true">
        <circle cx="40" cy="40" r={R} fill="none" stroke="var(--track)" strokeWidth="8" />
        <circle
          cx="40"
          cy="40"
          r={R}
          fill="none"
          stroke="var(--done)"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={C}
          strokeDashoffset={C * (1 - clamped / 100)}
          transform="rotate(-90 40 40)"
        />
      </svg>
      <span className={styles.ringText}>{clamped}%</span>
    </div>
  );
}
