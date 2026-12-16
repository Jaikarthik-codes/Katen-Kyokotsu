import { delay, http, HttpResponse } from "msw";
import type {
  Badge,
  DayStat,
  Entry,
  EntryWriteResult,
  Routine,
  Settings,
  TodayItem,
  TodayResponse,
} from "../api/types";
import { server } from "./server";

export function makeRoutine(over: Partial<Routine> & Pick<Routine, "id" | "name">): Routine {
  return {
    description: null,
    type: "check",
    target_count: null,
    unit: null,
    target_minutes: null,
    target_time: null,
    time_of_day: "morning",
    schedule_type: "daily",
    weekdays: null,
    times_per_week: null,
    category_id: null,
    category: null,
    icon: "circle",
    reminder_time: null,
    start_date: "2026-01-01",
    status: "active",
    paused_at: null,
    position: 0,
    created_at: "2026-01-01T00:00:00Z",
    ...over,
  };
}

export function makeEntry(over: Partial<Entry> & Pick<Entry, "routine_id">): Entry {
  return {
    date: "2026-12-14",
    done: false,
    value: 0,
    logged_time: null,
    skipped: false,
    skip_reason: null,
    note: null,
    timer_started_at: null,
    ...over,
  };
}

export function makeItem(
  routine: Routine,
  over: Partial<Omit<TodayItem, "routine">> = {},
): TodayItem {
  return {
    routine,
    entry: null,
    completed: false,
    late: false,
    skipped: false,
    streak: 0,
    best_streak: 0,
    week_progress: null,
    ...over,
  };
}

export const MEDITATE = makeItem(makeRoutine({ id: "r-med", name: "Meditate", description: "Ten quiet minutes" }));
export const WATER = makeItem(
  makeRoutine({ id: "r-water", name: "Drink water", type: "count", target_count: 8, unit: "glasses" }),
  { entry: makeEntry({ routine_id: "r-water", value: 5 }) },
);
export const JOURNAL = makeItem(makeRoutine({ id: "r-jour", name: "Journal", time_of_day: "evening" }), {
  entry: makeEntry({ routine_id: "r-jour", done: true }),
  completed: true,
  streak: 4,
  best_streak: 9,
});

// 3 due, 1 completed; groups morning + evening.
export const TODAY_FIXTURE: TodayResponse = {
  date: "2026-12-14",
  progress: { due: 3, completed: 1, percent: 33 },
  groups: [
    { time_of_day: "morning", items: [MEDITATE, WATER] },
    { time_of_day: "evening", items: [JOURNAL] },
  ],
  week_goal_met: [],
};

export const SETTINGS_FIXTURE: Settings = {
  display_name: "Owner",
  timezone: "Asia/Tokyo",
  week_start: 0,
  theme: "shinobi-ember",
  custom_theme: null,
  daily_summary_time: null,
  reminders_enabled: false,
};

export function todayHandler(data: TodayResponse | ((date: string | null) => TodayResponse)) {
  return http.get("/api/today", ({ request }) => {
    const date = new URL(request.url).searchParams.get("date");
    return HttpResponse.json(typeof data === "function" ? data(date) : data);
  });
}

export const settingsHandler = http.get("/api/settings", () => HttpResponse.json(SETTINGS_FIXTURE));

export function heatmapHandler(stats: DayStat[] = []) {
  return http.get("/api/stats/heatmap", () => HttpResponse.json(stats));
}

/** Registers the always-needed side endpoints; call before rendering the page. */
export function useSideHandlers() {
  server.use(settingsHandler, heatmapHandler());
}

export function writeResult(over: Partial<EntryWriteResult> & { routine_id: string }): EntryWriteResult {
  const { routine_id, ...rest } = over;
  return {
    entry: makeEntry({ routine_id }),
    completed: true,
    late: false,
    streak: 1,
    new_badges: [],
    ...rest,
  };
}

export function badge(code: string): Badge {
  return { code, routine_id: null, routine_name: null, earned_at: "2026-12-14T08:00:00Z" };
}

/** Captures JSON bodies of requests for a method+path; responds with `respond(body)`. */
export function captureWrites(
  method: "put" | "post" | "delete",
  path: string,
  respond: (body: unknown) => Response = () => HttpResponse.json(writeResult({ routine_id: "x" })),
  delayMs = 0,
) {
  const bodies: unknown[] = [];
  server.use(
    http[method](path, async ({ request }) => {
      const text = await request.text();
      bodies.push(text ? JSON.parse(text) : undefined);
      if (delayMs) await delay(delayMs);
      return respond(bodies[bodies.length - 1]);
    }),
  );
  return bodies;
}
