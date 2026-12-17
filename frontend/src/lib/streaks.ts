import type { ScheduleType } from "../api/types";

export type StreakUnit = "day" | "week";

/** Times-per-week routines count their streaks in weeks; every other schedule counts days. */
export function streakUnitOf(schedule: ScheduleType): StreakUnit {
  return schedule === "times_per_week" ? "week" : "day";
}

/** e.g. "5 day streak", "3 week streak". */
export function streakLabel(count: number, unit: StreakUnit): string {
  return `${count} ${unit} streak`;
}
