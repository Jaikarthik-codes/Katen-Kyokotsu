import type { RoutineInput } from "../../api/types";

export type RoutineErrors = Partial<Record<keyof RoutineInput, string>>;

/** The backend's cap on a routine description. */
export const DESCRIPTION_MAX = 500;

const inRange = (n: number | null | undefined, lo: number, hi: number) =>
  typeof n === "number" && Number.isInteger(n) && n >= lo && n <= hi;

/** Same rules as the backend's validate_routine_fields. */
export function validateRoutine(input: RoutineInput): RoutineErrors {
  const errors: RoutineErrors = {};
  const name = input.name.trim();
  if (!name) errors.name = "Name is required.";
  else if (name.length > 80) errors.name = "Name must be 80 characters or fewer.";
  if ((input.description ?? "").trim().length > DESCRIPTION_MAX) {
    errors.description = `Description must be ${DESCRIPTION_MAX} characters or fewer.`;
  }

  if (input.type === "count") {
    if (!inRange(input.target_count, 1, 1000)) errors.target_count = "Enter a target from 1 to 1000.";
    if ((input.unit ?? "").length > 20) errors.unit = "Unit must be 20 characters or fewer.";
  } else if (input.type === "duration") {
    if (!inRange(input.target_minutes, 1, 1440)) errors.target_minutes = "Enter minutes from 1 to 1440.";
  } else if (input.type === "time") {
    if (!input.target_time) errors.target_time = "Pick a target time.";
  }

  if (input.schedule_type === "weekdays") {
    const days = input.weekdays ?? [];
    if (days.length < 1 || days.some((d) => !inRange(d, 0, 6))) errors.weekdays = "Choose at least one day.";
  } else if (input.schedule_type === "times_per_week") {
    if (!inRange(input.times_per_week, 1, 7)) errors.times_per_week = "Enter 1 to 7 times per week.";
  }
  return errors;
}

/** Clears every target the type does not use and the schedule field the schedule does not use. */
export function cleanRoutine(input: RoutineInput): RoutineInput {
  const t = input.type;
  const s = input.schedule_type ?? "daily";
  const description = input.description?.trim();
  const unit = input.unit?.trim();
  return {
    ...input,
    name: input.name.trim(),
    description: description ? description : null,
    target_count: t === "count" ? (input.target_count ?? null) : null,
    unit: t === "count" && unit ? unit : null,
    target_minutes: t === "duration" ? (input.target_minutes ?? null) : null,
    target_time: t === "time" ? (input.target_time ?? null) : null,
    weekdays: s === "weekdays" ? [...(input.weekdays ?? [])].sort((a, b) => a - b) : null,
    times_per_week: s === "times_per_week" ? (input.times_per_week ?? null) : null,
  };
}
