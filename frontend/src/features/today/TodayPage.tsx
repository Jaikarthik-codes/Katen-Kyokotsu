import { useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import type { TimeOfDay, TodayItem } from "../../api/types";
import { addDays, formatLong } from "../../lib/dates";
import { DateSwitcher } from "./DateSwitcher";
import { ProgressCard } from "./ProgressCard";
import { RoutineRow } from "./RoutineRow";
import { useToday } from "./useToday";
import styles from "./TodayPage.module.css";

const GROUP_LABELS: Record<TimeOfDay, string> = {
  morning: "Morning",
  afternoon: "Afternoon",
  evening: "Evening",
  anytime: "Anytime",
};

export function TodayPage() {
  // null = the server's current day.
  const [viewDate, setViewDate] = useState<string | null>(null);
  const current = useToday();
  const viewed = useToday(viewDate ?? undefined);

  const currentDate = current.data?.date;
  const data = viewed.data;

  if (viewed.isPending) {
    return (
      <main className={styles.page}>
        <p className={styles.note}>Loading…</p>
      </main>
    );
  }
  if (viewed.isError || !data) {
    return (
      <main className={styles.page}>
        <p className={styles.note}>Couldn't load your routines.</p>
        <button type="button" className={styles.retry} onClick={() => void viewed.refetch()}>
          Try again
        </button>
      </main>
    );
  }

  const isCurrentDay = currentDate === undefined || data.date >= currentDate;
  const empty = data.groups.length === 0 && data.week_goal_met.length === 0;

  const goNext = () => {
    const next = addDays(data.date, 1);
    setViewDate(currentDate !== undefined && next >= currentDate ? null : next);
  };

  const rows = (items: TodayItem[]) => (
    <ul className={styles.list}>
      {items.map((item) => (
        <RoutineRow key={item.routine.id} item={item} date={data.date} isCurrentDay={isCurrentDay} />
      ))}
    </ul>
  );

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.date}>{formatLong(data.date)}</p>
          <h1 className={styles.title}>{viewDate === null ? "Today" : "Past day"}</h1>
        </div>
        <nav className={styles.headerActions} aria-label="Routines">
          <Link to="/routines" className={styles.manage}>
            Manage
          </Link>
          <Link to="/routines/new" className={styles.add} aria-label="Add routine">
            <Plus size={20} aria-hidden="true" />
          </Link>
        </nav>
      </header>

      <DateSwitcher
        isPast={viewDate !== null}
        canGoNext={!isCurrentDay}
        onPrevious={() => setViewDate(addDays(data.date, -1))}
        onNext={goNext}
        onToday={() => setViewDate(null)}
      />

      <ProgressCard data={data} />

      {empty ? (
        <section className={styles.empty}>
          <p className={styles.emptyTitle}>No routines yet</p>
          <Link to="/routines/new" className={styles.emptyLink}>
            Add your first routine
          </Link>
        </section>
      ) : null}

      {data.groups.map((group) => (
        <section key={group.time_of_day} className={styles.group}>
          <div className={styles.groupHead}>
            <h2>{GROUP_LABELS[group.time_of_day]}</h2>
            <span className={styles.count}>
              {group.items.filter((i) => i.completed).length}/{group.items.length}
            </span>
          </div>
          {rows(group.items)}
        </section>
      ))}

      {data.week_goal_met.length > 0 ? (
        <details className={styles.group}>
          <summary className={styles.summary}>Weekly goals met ({data.week_goal_met.length})</summary>
          {rows(data.week_goal_met)}
        </details>
      ) : null}
    </main>
  );
}
