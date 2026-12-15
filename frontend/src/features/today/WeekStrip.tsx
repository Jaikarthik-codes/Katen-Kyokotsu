import type { DayStat } from "../../api/types";
import { addDays, isoRange, weekdayOf } from "../../lib/dates";
import styles from "./TodayPage.module.css";

const LETTERS = ["M", "T", "W", "T", "F", "S", "S"];

export function WeekStrip({ date, stats }: { date: string; stats: DayStat[] | undefined }) {
  const byDate = new Map((stats ?? []).map((s) => [s.date, s]));
  return (
    <ol className={styles.strip} aria-label="Last 7 days">
      {isoRange(addDays(date, -6), date).map((day) => {
        const percent = byDate.get(day)?.percent ?? 0;
        const fill = percent >= 100 ? styles.full : percent > 0 ? styles.partial : "";
        return (
          <li key={day} className={styles.stripDay}>
            <span
              className={`${styles.dot} ${fill} ${day === date ? styles.current : ""}`}
              aria-label={`${day}: ${percent}%`}
              role="img"
            />
            <span className={styles.stripLetter} aria-hidden="true">
              {LETTERS[weekdayOf(day)]}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
