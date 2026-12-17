import { useRef, useState } from "react";
import { Check, Flame, MoreVertical } from "lucide-react";
import type { SkipReason, TodayItem } from "../../api/types";
import { RoutineIcon } from "../../components/RoutineIcon";
import { streakLabel, streakUnitOf } from "../../lib/streaks";
import { SkipSheet } from "./SkipSheet";
import { Stepper } from "./Stepper";
import { TimeLogButton } from "./TimeLogButton";
import { TimerButton } from "./TimerButton";
import { useClearEntry, useEntryMutation, useTimer } from "./useToday";
import type { EntryWrite } from "./useToday";
import styles from "./RoutineRow.module.css";

/** "HH:MM" or "HH:MM:SS" -> "h:mm AM". */
function formatClock(time: string): string {
  const [h, m] = time.split(":").map(Number);
  const suffix = h >= 12 ? "PM" : "AM";
  return `${h % 12 === 0 ? 12 : h % 12}:${String(m).padStart(2, "0")} ${suffix}`;
}

export function routineMeta(item: TodayItem): string {
  const { routine, entry } = item;
  const value = entry?.value ?? 0;
  switch (routine.type) {
    case "count":
      return [`${value} of ${routine.target_count ?? 0}`, routine.unit].filter(Boolean).join(" ");
    case "duration":
      return `${value} of ${routine.target_minutes ?? 0} min`;
    case "time":
      if (entry?.logged_time) {
        return `${item.late ? "Late:" : "Done at"} ${formatClock(entry.logged_time)}`;
      }
      return routine.target_time ? `Target ${formatClock(routine.target_time)}` : "";
    case "check":
      return routine.description ?? "";
  }
}

interface Props {
  item: TodayItem;
  /** The date being viewed (server date). */
  date: string;
  /** True when `date` is the server's current day. */
  isCurrentDay: boolean;
}

export function RoutineRow({ item, date, isCurrentDay }: Props) {
  const { routine, entry } = item;
  const name = routine.name;
  const write = useEntryMutation();
  const timer = useTimer();
  const clear = useClearEntry();
  const [menuOpen, setMenuOpen] = useState(false);
  const [skipOpen, setSkipOpen] = useState(false);

  const busy = write.isPending || timer.isPending || clear.isPending;
  const target = { routineId: routine.id, date };
  // isPending only updates after a render, so a ref blocks a second tap in the same tick.
  const locked = useRef(false);
  const guarded = (start: (settle: { onSettled: () => void }) => void) => {
    if (busy || locked.current) return;
    locked.current = true;
    start({ onSettled: () => (locked.current = false) });
  };
  const send = (body: EntryWrite) => guarded((settle) => write.mutate({ ...target, body }, settle));
  const runTimer = (action: "start" | "stop") => guarded((settle) => timer.mutate({ ...target, action }, settle));
  const value = entry?.value ?? 0;

  const streakUnit = streakUnitOf(routine.schedule_type);
  const meta = item.skipped
    ? `Skipped${entry?.skip_reason ? ` (${entry.skip_reason})` : ""}`
    : routineMeta(item);

  let control = null;
  if (!item.skipped) {
    switch (routine.type) {
      case "check":
        control = (
          <button
            type="button"
            className={`${styles.check} ${item.completed ? styles.checked : ""}`}
            aria-pressed={item.completed}
            aria-label={`${item.completed ? "Undo" : "Complete"} ${name}`}
            disabled={busy}
            onClick={() => send({ done: !item.completed })}
          >
            <Check size={20} aria-hidden="true" />
          </button>
        );
        break;
      case "count":
        control = <Stepper name={name} value={value} disabled={busy} onChange={(v) => send({ value: v })} />;
        break;
      case "duration":
        control = isCurrentDay ? (
          <TimerButton
            name={name}
            startedAt={entry?.timer_started_at ?? null}
            disabled={busy}
            onStart={() => runTimer("start")}
            onStop={() => runTimer("stop")}
          />
        ) : (
          <Stepper name={name} value={value} step={5} disabled={busy} onChange={(v) => send({ value: v })} />
        );
        break;
      case "time":
        control = (
          <TimeLogButton
            name={name}
            isCurrentDay={isCurrentDay}
            initialTime={entry?.logged_time ?? routine.target_time}
            disabled={busy}
            onLog={(time) => send({ logged_time: time })}
          />
        );
        break;
    }
  }

  const skipWith = (reason: SkipReason) => {
    setSkipOpen(false);
    send({ skipped: true, skip_reason: reason });
  };

  return (
    <li className={`${styles.row} ${item.completed ? styles.rowDone : ""} ${item.skipped ? styles.rowSkipped : ""}`}>
      <span className={styles.icon}>
        <RoutineIcon name={routine.icon} />
      </span>
      <div className={styles.body}>
        <div className={styles.name}>{name}</div>
        <div className={styles.meta}>
          {meta ? <span>{meta}</span> : null}
          {item.streak > 0 ? (
            <span className={styles.chip} title={streakLabel(item.streak, streakUnit)}>
              <Flame size={12} aria-hidden="true" />
              {item.streak}
              <span className={styles.srOnly}> {streakUnit} streak</span>
            </span>
          ) : null}
          {item.week_progress ? (
            <span className={styles.chip}>
              {item.week_progress.done} of {item.week_progress.target} this week
            </span>
          ) : null}
          {item.late ? <span className={`${styles.chip} ${styles.late}`}>Late</span> : null}
        </div>
      </div>
      <div className={styles.controls}>{control}</div>
      <div className={styles.menuWrap}>
        <button
          type="button"
          className={styles.iconButton}
          aria-label={`More actions for ${name}`}
          aria-haspopup="menu"
          aria-expanded={menuOpen}
          disabled={busy}
          onClick={() => setMenuOpen((open) => !open)}
        >
          <MoreVertical size={18} aria-hidden="true" />
        </button>
        {menuOpen ? (
          <div className={styles.menu} role="menu">
            {item.skipped ? (
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  send({ skipped: false });
                }}
              >
                Unskip
              </button>
            ) : (
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  setSkipOpen(true);
                }}
              >
                Skip
              </button>
            )}
            {entry ? (
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  guarded((settle) => clear.mutate(target, settle));
                }}
              >
                Clear
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
      {skipOpen ? <SkipSheet name={name} onPick={skipWith} onCancel={() => setSkipOpen(false)} /> : null}
    </li>
  );
}
