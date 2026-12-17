import { useState } from "react";
import type { FormEvent } from "react";
import type { RoutineInput, RoutineType, ScheduleType, TimeOfDay } from "../../api/types";
import { ICON_KEYS } from "../../components/icons";
import { RoutineIcon } from "../../components/RoutineIcon";
import styles from "./routines.module.css";
import { useCategories } from "./useRoutines";
import { cleanRoutine, DESCRIPTION_MAX, validateRoutine } from "./validateRoutine";
import type { RoutineErrors } from "./validateRoutine";

const TYPES: { value: RoutineType; label: string }[] = [
  { value: "check", label: "Yes/No" },
  { value: "count", label: "Count" },
  { value: "duration", label: "Duration" },
  { value: "time", label: "Time" },
];
const SCHEDULES: { value: ScheduleType; label: string }[] = [
  { value: "daily", label: "Every day" },
  { value: "weekdays", label: "Chosen days" },
  { value: "times_per_week", label: "Times per week" },
];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TIMES_OF_DAY: TimeOfDay[] = ["morning", "afternoon", "evening", "anytime"];

const hhmm = (t: string | null | undefined) => (t ? t.slice(0, 5) : "");
const toNum = (s: string) => (s.trim() === "" ? null : Number(s));

interface Props {
  initial?: Partial<RoutineInput>;
  onSubmit: (body: RoutineInput) => void;
  submitting?: boolean;
  /** Field errors from a backend 422. */
  serverErrors?: Partial<Record<string, string>>;
}

export function RoutineForm({ initial, onSubmit, submitting = false, serverErrors }: Props) {
  const categories = useCategories();
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [type, setType] = useState<RoutineType>(initial?.type ?? "check");
  const [targetCount, setTargetCount] = useState(String(initial?.target_count ?? ""));
  const [unit, setUnit] = useState(initial?.unit ?? "");
  const [targetMinutes, setTargetMinutes] = useState(String(initial?.target_minutes ?? ""));
  const [targetTime, setTargetTime] = useState(hhmm(initial?.target_time));
  const [timeOfDay, setTimeOfDay] = useState<TimeOfDay>(initial?.time_of_day ?? "anytime");
  const [schedule, setSchedule] = useState<ScheduleType>(initial?.schedule_type ?? "daily");
  const [weekdays, setWeekdays] = useState<number[]>(initial?.weekdays ?? []);
  const [perWeek, setPerWeek] = useState(String(initial?.times_per_week ?? ""));
  const [categoryId, setCategoryId] = useState(initial?.category_id ?? "");
  const [icon, setIcon] = useState(initial?.icon ?? "circle");
  const [reminder, setReminder] = useState(hhmm(initial?.reminder_time));
  const [startDate, setStartDate] = useState(initial?.start_date ?? "");
  const [errors, setErrors] = useState<RoutineErrors>({});

  const err = (k: keyof RoutineInput) => errors[k] ?? serverErrors?.[k];

  const toggleDay = (d: number) =>
    setWeekdays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const input: RoutineInput = {
      name,
      description,
      type,
      target_count: toNum(targetCount),
      unit,
      target_minutes: toNum(targetMinutes),
      target_time: targetTime || null,
      time_of_day: timeOfDay,
      schedule_type: schedule,
      weekdays,
      times_per_week: toNum(perWeek),
      category_id: categoryId || null,
      icon,
      reminder_time: reminder || null,
    };
    if (startDate) input.start_date = startDate;
    const found = validateRoutine(input);
    setErrors(found);
    if (Object.keys(found).length === 0) onSubmit(cleanRoutine(input));
  };

  const fieldError = (k: keyof RoutineInput) =>
    err(k) ? (
      <p className={styles.error} role="alert">
        {err(k)}
      </p>
    ) : null;

  return (
    <form className={styles.form} onSubmit={submit} noValidate>
      <label className={styles.field}>
        <span>Name</span>
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={200} />
        {fieldError("name")}
      </label>
      <label className={styles.field}>
        <span>Description</span>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          rows={2}
          maxLength={DESCRIPTION_MAX}
        />
        {fieldError("description")}
      </label>

      <fieldset className={styles.group}>
        <legend>Type</legend>
        <div className={styles.segments}>
          {TYPES.map((t) => (
            <label key={t.value} className={styles.segment}>
              <input
                type="radio"
                name="type"
                checked={type === t.value}
                onChange={() => setType(t.value)}
              />
              <span>{t.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      {type === "count" && (
        <div className={styles.row}>
          <label className={styles.field}>
            <span>Target</span>
            <input type="number" inputMode="numeric" value={targetCount} onChange={(e) => setTargetCount(e.target.value)} />
            {fieldError("target_count")}
          </label>
          <label className={styles.field}>
            <span>Unit</span>
            <input value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="glasses" />
            {fieldError("unit")}
          </label>
        </div>
      )}
      {type === "duration" && (
        <label className={styles.field}>
          <span>Target minutes</span>
          <input
            type="number"
            inputMode="numeric"
            value={targetMinutes}
            onChange={(e) => setTargetMinutes(e.target.value)}
          />
          {fieldError("target_minutes")}
        </label>
      )}
      {type === "time" && (
        <label className={styles.field}>
          <span>Target time</span>
          <input type="time" value={targetTime} onChange={(e) => setTargetTime(e.target.value)} />
          {fieldError("target_time")}
        </label>
      )}

      <fieldset className={styles.group}>
        <legend>Schedule</legend>
        <div className={styles.segments}>
          {SCHEDULES.map((s) => (
            <label key={s.value} className={styles.segment}>
              <input
                type="radio"
                name="schedule"
                checked={schedule === s.value}
                onChange={() => setSchedule(s.value)}
              />
              <span>{s.label}</span>
            </label>
          ))}
        </div>
        {schedule === "weekdays" && (
          <div className={styles.days}>
            {DAYS.map((d, i) => (
              <button
                key={d}
                type="button"
                className={styles.chip}
                aria-pressed={weekdays.includes(i)}
                onClick={() => toggleDay(i)}
              >
                {d}
              </button>
            ))}
          </div>
        )}
        {fieldError("weekdays")}
        {schedule === "times_per_week" && (
          <label className={styles.field}>
            <span>Times per week (1–7)</span>
            <input
              type="number"
              inputMode="numeric"
              min={1}
              max={7}
              value={perWeek}
              onChange={(e) => setPerWeek(e.target.value)}
            />
            {fieldError("times_per_week")}
          </label>
        )}
      </fieldset>

      <label className={styles.field}>
        <span>Time of day</span>
        <select value={timeOfDay} onChange={(e) => setTimeOfDay(e.target.value as TimeOfDay)}>
          {TIMES_OF_DAY.map((t) => (
            <option key={t} value={t}>
              {t[0].toUpperCase() + t.slice(1)}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        <span>Category</span>
        <select value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
          <option value="">None</option>
          {categories.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>

      <fieldset className={styles.group}>
        <legend>Icon</legend>
        <div className={styles.icons}>
          {ICON_KEYS.map((k) => (
            <button
              key={k}
              type="button"
              className={styles.iconBtn}
              aria-label={k}
              aria-pressed={icon === k}
              onClick={() => setIcon(k)}
            >
              <RoutineIcon name={k} />
            </button>
          ))}
        </div>
      </fieldset>

      <div className={styles.row}>
        <label className={styles.field}>
          <span>Reminder time (optional)</span>
          <input type="time" value={reminder} onChange={(e) => setReminder(e.target.value)} />
        </label>
        <label className={styles.field}>
          <span>Start date</span>
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </label>
      </div>

      <button type="submit" className={styles.primary} disabled={submitting}>
        Save
      </button>
    </form>
  );
}
