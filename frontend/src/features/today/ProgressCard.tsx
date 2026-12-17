import { Flame } from "lucide-react";
import type { TodayItem, TodayResponse } from "../../api/types";
import { addDays } from "../../lib/dates";
import { streakLabel, streakUnitOf } from "../../lib/streaks";
import { ProgressRing } from "./ProgressRing";
import { WeekStrip } from "./WeekStrip";
import { useWeekStats } from "./useToday";
import styles from "./TodayPage.module.css";

function leftText({ due, completed }: TodayResponse["progress"]): string {
  if (due === 0) return "Nothing due";
  if (completed >= due) return "All done. Great day!";
  return `${due - completed} left for today`;
}

/** Day and week streaks don't compare: the best daily streak, else the best weekly one. */
function bestStreak(items: TodayItem[]): string | null {
  for (const unit of ["day", "week"] as const) {
    const best = items
      .filter((i) => streakUnitOf(i.routine.schedule_type) === unit)
      .reduce((max, i) => Math.max(max, i.streak), 0);
    if (best > 0) return streakLabel(best, unit);
  }
  return null;
}

export function ProgressCard({ data }: { data: TodayResponse }) {
  const { date, progress } = data;
  const { data: stats } = useWeekStats(addDays(date, -6), date, true);
  const streak = bestStreak([...data.groups.flatMap((g) => g.items), ...data.week_goal_met]);

  return (
    <section className={styles.progress} aria-label="Progress">
      <div className={styles.progressTop}>
        <ProgressRing percent={progress.percent} />
        <div>
          <p className={styles.progressMain}>
            {progress.completed} of {progress.due} done
          </p>
          <p className={styles.progressSub}>{leftText(progress)}</p>
          {streak ? (
            <p className={styles.streak}>
              <Flame size={14} aria-hidden="true" /> {streak}
            </p>
          ) : null}
        </div>
      </div>
      <WeekStrip date={date} stats={stats} />
    </section>
  );
}
