// Mirrors the backend API exactly (snake_case). Dates are "YYYY-MM-DD",
// times are "HH:MM" or "HH:MM:SS", datetimes are ISO 8601 strings, ids are UUID strings.

export type RoutineType = "check" | "count" | "duration" | "time";
export type TimeOfDay = "morning" | "afternoon" | "evening" | "anytime";
export type ScheduleType = "daily" | "weekdays" | "times_per_week";
export type RoutineStatus = "active" | "paused" | "archived";
export type SkipReason = "sick" | "travel" | "rest" | "paused" | "other";
export type ThemeKey =
  | "shinobi-ember"
  | "midnight-focus"
  | "sunrise"
  | "zen-garden"
  | "sakura-night"
  | "stardust"
  | "custom";

export interface AuthStatus {
  pin_set: boolean;
  unlocked: boolean;
}

export interface CustomTheme {
  bg: string;
  card: string;
  text: string;
  muted: string;
  accent: string;
  accent_ink: string;
  done: string;
  warm: string;
  font: string;
  radius: number;
}

export interface Settings {
  display_name: string;
  timezone: string;
  week_start: number;
  theme: ThemeKey;
  custom_theme: CustomTheme | null;
  daily_summary_time: string | null;
  reminders_enabled: boolean;
}

export interface Category {
  id: string;
  name: string;
  color: string;
  icon: string;
  position: number;
}

export interface Routine {
  id: string;
  name: string;
  description: string | null;
  type: RoutineType;
  target_count: number | null;
  unit: string | null;
  target_minutes: number | null;
  target_time: string | null;
  time_of_day: TimeOfDay;
  schedule_type: ScheduleType;
  weekdays: number[] | null;
  times_per_week: number | null;
  category_id: string | null;
  category: Category | null;
  icon: string;
  reminder_time: string | null;
  start_date: string;
  status: RoutineStatus;
  paused_at: string | null;
  position: number;
  created_at: string;
}

export interface RoutineInput {
  name: string;
  description?: string | null;
  type: RoutineType;
  target_count?: number | null;
  unit?: string | null;
  target_minutes?: number | null;
  target_time?: string | null;
  time_of_day?: TimeOfDay;
  schedule_type?: ScheduleType;
  weekdays?: number[] | null;
  times_per_week?: number | null;
  category_id?: string | null;
  icon?: string;
  reminder_time?: string | null;
  start_date?: string;
}

export interface Entry {
  routine_id: string;
  date: string;
  done: boolean;
  value: number;
  logged_time: string | null;
  skipped: boolean;
  skip_reason: SkipReason | null;
  note: string | null;
  timer_started_at: string | null;
}

export interface Badge {
  code: string;
  routine_id: string | null;
  routine_name: string | null;
  earned_at: string;
}

export interface EntryWriteResult {
  entry: Entry;
  completed: boolean;
  late: boolean;
  streak: number;
  new_badges: Badge[];
}

export interface TodayItem {
  routine: Routine;
  entry: Entry | null;
  completed: boolean;
  late: boolean;
  skipped: boolean;
  streak: number;
  best_streak: number;
  week_progress: { done: number; target: number } | null;
}

export interface TodayResponse {
  date: string;
  progress: { due: number; completed: number; percent: number };
  groups: { time_of_day: TimeOfDay; items: TodayItem[] }[];
  week_goal_met: TodayItem[];
}

export interface DayStat {
  date: string;
  due: number;
  completed: number;
  percent: number;
}

export interface Overview {
  period: "week" | "month";
  start: string;
  end: string;
  days: DayStat[];
  totals: { due: number; completed: number; percent: number };
  best_weekday: number | null;
  worst_weekday: number | null;
}

export type HeatState = "completed" | "late" | "partial" | "missed" | "skipped" | "not_due";

export interface RoutineStats {
  routine_id: string;
  current_streak: number;
  best_streak: number;
  completion_rate_30d: number;
  total_completions: number;
  heatmap: { date: string; state: HeatState }[];
}

export interface Journal {
  date: string;
  mood: number | null;
  energy: number | null;
  sleep_hours: number | null;
  note: string | null;
}

export type JournalWriteResult = Journal & { new_badges: Badge[] };

export interface Gamification {
  xp: number;
  level: number;
  xp_into_level: number;
  xp_for_next_level: number;
  completions: number;
  badges: Badge[];
}

export interface Device {
  id: string;
  label: string;
  created_at: string;
  last_seen_at: string;
  current: boolean;
}

export interface PushReport {
  sent: number;
  removed: number;
  failed: number;
}

export type RoutineDraft = Omit<RoutineInput, "start_date" | "category_id"> & {
  category_name: string | null;
  why: string | null;
};

export interface AIReview {
  id: string;
  period_start: string;
  period_end: string;
  content: string;
  model: string;
  created_at: string;
}
