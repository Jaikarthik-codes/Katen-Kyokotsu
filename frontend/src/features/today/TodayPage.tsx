import { useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import type { TimeOfDay, TodayItem } from "../../api/types";
import { addDays, formatLong } from "../../lib/dates";
import { useRoutines } from "../routines/useRoutines";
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
  // The day on screen: while another day loads this is still the previous one (see useToday).
  const data = viewed.data;
  const nothingListed = !!data && data.groups.length === 0 && data.week_goal_met.length === 0;
  // Asked for only when nothing is listed, to tell a first run from a day with nothing due.
  const allRoutines = useRoutines("all", nothingListed);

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
  // The day being navigated to, which may still be loading.
  const navDate = viewDate ?? data.date;

  const goNext = () => {
    const next = addDays(navDate, 1);
    setViewDate(currentDate !== undefined && next >= currentDate ? null : next);
  };

  const rows = (items: TodayItem[]) => (
    <ul className={styles.list}>
      {items.map((item) => (
        // Keyed by date as well, so a row's local state (e.g. a typed time) never carries over to another day.
        <RoutineRow key={`${data.date}:${item.routine.id}`} item={item} date={data.date} isCurrentDay={isCurrentDay} />
      ))}
    </ul>
  );

  let empty: ReactNode = null;
  if (nothingListed && allRoutines.data?.length === 0) {
    empty = (
      <section className={styles.empty}>
        <p className={styles.emptyTitle}>No routines yet</p>
        <Link to="/routines/new" className={styles.emptyLink}>
          Add your first routine
        </Link>
      </section>
    );
  } else if (nothingListed && !allRoutines.isPending) {
    empty = (
      <section className={styles.empty}>
        <p className={styles.emptyTitle}>{isCurrentDay ? "Nothing due today" : "Nothing due on this day"}</p>
        <Link to="/routines" className={styles.emptyLink}>
          Manage routines
        </Link>
      </section>
    );
  }

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.date}>{formatLong(data.date)}</p>
          <h1 className={styles.title}>{isCurrentDay ? "Today" : "Past day"}</h1>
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
        canGoNext={currentDate !== undefined && navDate < currentDate}
        onPrevious={() => setViewDate(addDays(navDate, -1))}
        onNext={goNext}
        onToday={() => setViewDate(null)}
      />

      <ProgressCard data={data} />

      {empty}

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
