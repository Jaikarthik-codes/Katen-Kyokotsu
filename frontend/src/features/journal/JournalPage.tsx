import { useState } from "react";
import { Minus, Plus } from "lucide-react";
import type { Journal } from "../../api/types";
import { addDays, formatLong } from "../../lib/dates";
import { DateSwitcher } from "../today/DateSwitcher";
import { useToday } from "../today/useToday";
import { MoodPicker } from "./MoodPicker";
import { useJournalDay, useJournalList, useSaveJournal } from "./useJournal";
import styles from "./journal.module.css";

const MOOD_LABELS = ["Awful", "Bad", "Okay", "Good", "Great"] as const;
const ENERGY_LABELS = ["Very low", "Low", "Okay", "High", "Very high"] as const;
const NOTE_MAX = 2000;
const SLEEP_STEP = 0.5;
const SLEEP_START = 7;
const RECENT_DAYS = 14;

function JournalForm({ date, entry }: { date: string; entry: Journal | null }) {
  const [mood, setMood] = useState<number | null>(entry?.mood ?? null);
  const [energy, setEnergy] = useState<number | null>(entry?.energy ?? null);
  const [sleep, setSleep] = useState<number | null>(entry?.sleep_hours ?? null);
  const [note, setNote] = useState(entry?.note ?? "");
  const save = useSaveJournal();

  const stepSleep = (delta: number) =>
    setSleep((s) => (s === null ? SLEEP_START : Math.min(24, Math.max(0, s + delta))));

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (save.isPending) return;
    // PUT replaces the whole entry, so always send all four fields.
    save.mutate({ date, body: { mood, energy, sleep_hours: sleep, note } });
  };

  return (
    <form className={styles.form} onSubmit={onSubmit}>
      <MoodPicker legend="Mood" name="mood" labels={MOOD_LABELS} value={mood} onChange={setMood} />
      <MoodPicker legend="Energy" name="energy" labels={ENERGY_LABELS} value={energy} onChange={setEnergy} />

      <div className={styles.group}>
        <span className={styles.legend}>Sleep (hours)</span>
        <div className={styles.stepper}>
          <button
            type="button"
            className={styles.stepButton}
            aria-label="Decrease sleep"
            disabled={sleep !== null && sleep <= 0}
            onClick={() => stepSleep(-SLEEP_STEP)}
          >
            <Minus size={18} aria-hidden="true" />
          </button>
          <output className={styles.sleepValue} aria-label="Sleep hours">
            {sleep === null ? "—" : String(sleep)}
          </output>
          <button
            type="button"
            className={styles.stepButton}
            aria-label="Increase sleep"
            disabled={sleep !== null && sleep >= 24}
            onClick={() => stepSleep(SLEEP_STEP)}
          >
            <Plus size={18} aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className={styles.group}>
        <label className={styles.legend} htmlFor="journal-note">
          Note
        </label>
        <textarea
          id="journal-note"
          className={styles.note}
          rows={5}
          maxLength={NOTE_MAX}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <span className={styles.counter}>
          {note.length}/{NOTE_MAX}
        </span>
      </div>

      <button type="submit" className={styles.save} disabled={save.isPending}>
        Save
      </button>
    </form>
  );
}

function Recent({ today }: { today: string }) {
  const list = useJournalList(addDays(today, -(RECENT_DAYS - 1)), today);
  const rows = [...(list.data ?? [])].sort((a, b) => b.date.localeCompare(a.date));
  return (
    <section className={styles.recent}>
      <h2>Recent entries</h2>
      {rows.length === 0 ? (
        <p className={styles.muted}>Nothing written yet.</p>
      ) : (
        <ul className={styles.recentList}>
          {rows.map((r) => (
            <li key={r.date} className={styles.recentItem}>
              <strong>{formatLong(r.date)}</strong>
              <span className={styles.muted}>
                {[
                  r.mood !== null ? `Mood: ${MOOD_LABELS[r.mood - 1]}` : null,
                  r.energy !== null ? `Energy: ${ENERGY_LABELS[r.energy - 1]}` : null,
                  r.sleep_hours !== null ? `Sleep: ${r.sleep_hours} h` : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
              {r.note ? <span>{r.note}</span> : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function JournalPage() {
  // null = the server's current day.
  const [viewDate, setViewDate] = useState<string | null>(null);
  const current = useToday();
  const today = current.data?.date;
  // The day being navigated to; `shown` may still be the previous day while it loads.
  const date = viewDate ?? today;
  const day = useJournalDay(date);
  const shown = day.data;

  if (current.isError || day.isError) {
    return (
      <main className={styles.page}>
        <p className={styles.muted}>Couldn't load your journal.</p>
        <button
          type="button"
          className={styles.save}
          onClick={() => {
            void current.refetch();
            void day.refetch();
          }}
        >
          Try again
        </button>
      </main>
    );
  }
  if (!date || !today || !shown) {
    return (
      <main className={styles.page}>
        <p className={styles.muted}>Loading…</p>
      </main>
    );
  }

  const goNext = () => {
    const next = addDays(date, 1);
    setViewDate(next >= today ? null : next);
  };

  return (
    <main className={styles.page}>
      <header>
        <p className={styles.muted}>{formatLong(shown.date)}</p>
        <h1 className={styles.title}>Journal</h1>
      </header>
      <DateSwitcher
        isPast={viewDate !== null}
        canGoNext={date < today}
        onPrevious={() => setViewDate(addDays(date, -1))}
        onNext={goNext}
        onToday={() => setViewDate(null)}
      />
      <JournalForm key={shown.date} date={shown.date} entry={shown.entry} />
      <Recent today={today} />
    </main>
  );
}
