import { Flame } from "lucide-react";
import type { TodayResponse } from "../../api/types";
import { addDays } from "../../lib/dates";
import { ProgressRing } from "./ProgressRing";
import { WeekStrip } from "./WeekStrip";
import { useWeekStats } from "./useToday";
import styles from "./TodayPage.module.css";

function leftText({ due, completed }: TodayResponse["progress"]): string {
  if (due === 0) return "Nothing due";
  if (completed >= due) return "All done. Great day!";
  return `${due - completed} left for today`;
}

export function ProgressCard({ data }: { data: TodayResponse }) {
  const { date, progress } = data;
  const { data: stats } = useWeekStats(addDays(date, -6), date, true);
  const items = [...data.groups.flatMap((g) => g.items), ...data.week_goal_met];
  const bestStreak = items.reduce((max, i) => Math.max(max, i.streak), 0);

  return (
    <section className={styles.progress} aria-label="Progress">
      <div className={styles.progressTop}>
        <ProgressRing percent={progress.percent} />
        <div>
          <p className={styles.progressMain}>
            {progress.completed} of {progress.due} done
          </p>
          <p className={styles.progressSub}>{leftText(progress)}</p>
          {bestStreak > 0 ? (
            <p className={styles.streak}>
              <Flame size={14} aria-hidden="true" /> {bestStreak} day streak
            </p>
          ) : null}
        </div>
      </div>
      <WeekStrip date={date} stats={stats} />
    </section>
  );
}
