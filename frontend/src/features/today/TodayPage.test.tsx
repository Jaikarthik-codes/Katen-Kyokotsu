import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Routine, TodayItem, TodayResponse } from "../../api/types";
import { server } from "../../test/server";
import { renderWithProviders } from "../../test/render";
import {
  TODAY_FIXTURE,
  badge,
  captureWrites,
  makeEntry,
  makeItem,
  makeRoutine,
  todayHandler,
  useSideHandlers,
  writeResult,
} from "../../test/fixtures";
import { TodayPage } from "./TodayPage";

const NOTHING_DUE: TodayResponse = {
  date: "2026-12-14",
  progress: { due: 0, completed: 0, percent: 0 },
  groups: [],
  week_goal_met: [],
};

function dayWith(date: string, items: TodayItem[]): TodayResponse {
  return { ...NOTHING_DUE, date, groups: [{ time_of_day: "morning", items }] };
}

/** GET /routines answering `list`; records each request's status param. */
function routinesHandler(list: Routine[], statuses: (string | null)[] = []) {
  return http.get("/api/routines", ({ request }) => {
    statuses.push(new URL(request.url).searchParams.get("status"));
    return HttpResponse.json(list);
  });
}

beforeEach(() => useSideHandlers());
afterEach(() => vi.useRealTimers());

test("renders groups and progress", async () => {
  server.use(todayHandler(TODAY_FIXTURE));
  renderWithProviders(<TodayPage />);
  expect(await screen.findByText("1 of 3 done")).toBeInTheDocument();
  expect(screen.getByText("2 left for today")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Morning" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Evening" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Today" })).toBeInTheDocument();
});

test("shows the server date, not the device date", async () => {
  vi.setSystemTime(new Date("2026-12-13T19:00:00Z"));
  server.use(todayHandler({ ...TODAY_FIXTURE, date: "2026-12-14" }));
  renderWithProviders(<TodayPage />);
  expect(await screen.findByText("Monday, 14 December")).toBeInTheDocument();
});

test("check sends done:true once even on double click", async () => {
  server.use(todayHandler(TODAY_FIXTURE));
  // The save is slow, so the second tap lands while the first is in flight.
  const calls = captureWrites(
    "put",
    "/api/entries/:rid/:date",
    () => HttpResponse.json(writeResult({ routine_id: "r-med" })),
    100,
  );
  renderWithProviders(<TodayPage />);
  const btn = await screen.findByRole("button", { name: "Complete Meditate" });
  await userEvent.dblClick(btn);
  await waitFor(() => expect(btn).toBeDisabled());
  await waitFor(() => expect(btn).toBeEnabled());
  expect(calls).toEqual([{ done: true }]);
});

test("stepper increments count", async () => {
  server.use(todayHandler(TODAY_FIXTURE));
  const calls = captureWrites("put", "/api/entries/:rid/:date", () =>
    HttpResponse.json(writeResult({ routine_id: "r-water" })),
  );
  renderWithProviders(<TodayPage />);
  await userEvent.click(await screen.findByRole("button", { name: "One more (Drink water)" }));
  await waitFor(() => expect(calls).toEqual([{ value: 6 }]));
});

test("save failure shows message and refetches", async () => {
  let gets = 0;
  server.use(
    todayHandler(() => {
      gets += 1;
      return TODAY_FIXTURE;
    }),
    http.put("/api/entries/:rid/:date", () => HttpResponse.error()),
  );
  renderWithProviders(<TodayPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Complete Meditate" }));
  expect(await screen.findByText("Couldn't save. Check your connection.")).toBeInTheDocument();
  await waitFor(() => expect(gets).toBe(2));
});

test("empty state on first run", async () => {
  const statuses: (string | null)[] = [];
  server.use(todayHandler(NOTHING_DUE), routinesHandler([], statuses));
  renderWithProviders(<TodayPage />);
  expect(await screen.findByText("No routines yet")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Add your first routine" })).toHaveAttribute("href", "/routines/new");
  expect(statuses).toEqual(["all"]);
});

test("nothing due while routines exist points to managing them, not to a first routine", async () => {
  const gym = makeRoutine({ id: "r-gym", name: "Gym", schedule_type: "weekdays", weekdays: [1, 3] });
  server.use(todayHandler(NOTHING_DUE), routinesHandler([gym]));
  renderWithProviders(<TodayPage />);
  expect(await screen.findByText("Nothing due today")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Manage routines" })).toHaveAttribute("href", "/routines");
  expect(screen.queryByText("No routines yet")).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Add your first routine" })).not.toBeInTheDocument();
});

test("the routine list is not fetched while something is listed", async () => {
  const statuses: (string | null)[] = [];
  server.use(todayHandler(TODAY_FIXTURE), routinesHandler([], statuses));
  renderWithProviders(<TodayPage />);
  await screen.findByText("1 of 3 done");
  expect(statuses).toEqual([]);
});

test("progress card shows the best daily streak, without mixing in weekly streaks", async () => {
  const gym = makeItem(makeRoutine({ id: "r-gym", name: "Gym", schedule_type: "times_per_week", times_per_week: 3 }), {
    streak: 6,
    week_progress: { done: 1, target: 3 },
  });
  server.use(todayHandler({ ...TODAY_FIXTURE, groups: [...TODAY_FIXTURE.groups, { time_of_day: "anytime", items: [gym] }] }));
  renderWithProviders(<TodayPage />);
  const card = await screen.findByRole("region", { name: "Progress" });
  await within(card).findByText("4 day streak");
  expect(within(card).queryByText(/6 (day|week) streak/)).not.toBeInTheDocument();
});

test("progress card labels a weekly-only streak in weeks", async () => {
  const gym = makeItem(makeRoutine({ id: "r-gym", name: "Gym", schedule_type: "times_per_week", times_per_week: 3 }), {
    streak: 6,
    week_progress: { done: 1, target: 3 },
  });
  server.use(todayHandler(dayWith("2026-12-14", [gym])));
  renderWithProviders(<TodayPage />);
  const card = await screen.findByRole("region", { name: "Progress" });
  expect(await within(card).findByText("6 week streak")).toBeInTheDocument();
});

test("new badge shows a toast", async () => {
  server.use(todayHandler(TODAY_FIXTURE));
  captureWrites("put", "/api/entries/:rid/:date", () =>
    HttpResponse.json(writeResult({ routine_id: "r-med", new_badges: [badge("streak_7")] })),
  );
  renderWithProviders(<TodayPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Complete Meditate" }));
  expect(await screen.findByText("7-day streak")).toBeInTheDocument();
});

test("skip with reason", async () => {
  server.use(todayHandler(TODAY_FIXTURE));
  const calls = captureWrites("put", "/api/entries/:rid/:date", () =>
    HttpResponse.json(writeResult({ routine_id: "r-med" })),
  );
  renderWithProviders(<TodayPage />);
  await userEvent.click(await screen.findByRole("button", { name: "More actions for Meditate" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "Skip" }));
  await userEvent.click(screen.getByRole("button", { name: "Sick" }));
  await waitFor(() => expect(calls).toEqual([{ skipped: true, skip_reason: "sick" }]));
});

test("date switcher goes to the previous day and back to today", async () => {
  const requested: (string | null)[] = [];
  server.use(
    todayHandler((date) => {
      requested.push(date);
      return date ? { ...TODAY_FIXTURE, date } : TODAY_FIXTURE;
    }),
  );
  renderWithProviders(<TodayPage />);
  await screen.findByText("Monday, 14 December");
  expect(screen.getByRole("button", { name: "Next day" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Previous day" }));
  expect(await screen.findByText("Sunday, 13 December")).toBeInTheDocument();
  expect(requested).toContain("2026-12-13");
  expect(screen.getByRole("heading", { name: "Past day" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Back to today" }));
  expect(await screen.findByText("Monday, 14 December")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Today" })).toBeInTheDocument();
});

test("switching days keeps the shown day on screen until the other one loads", async () => {
  server.use(
    http.get("/api/today", async ({ request }) => {
      const date = new URL(request.url).searchParams.get("date");
      if (date) await delay(50);
      return HttpResponse.json(date ? { ...TODAY_FIXTURE, date } : TODAY_FIXTURE);
    }),
  );
  renderWithProviders(<TodayPage />);
  await screen.findByText("Monday, 14 December");
  await userEvent.click(screen.getByRole("button", { name: "Previous day" }));
  expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  expect(screen.getByText("Monday, 14 December")).toBeInTheDocument();
  expect(await screen.findByText("Sunday, 13 December")).toBeInTheDocument();
});

test("revisiting a cached past day shows that day's logged time", async () => {
  const wake = makeRoutine({ id: "r-wake", name: "Wake up", type: "time", target_time: "06:30:00" });
  const logged: Record<string, string> = { "2026-12-13": "07:10:00", "2026-12-12": "08:20:00" };
  server.use(
    todayHandler((date) => {
      const d = date ?? "2026-12-14";
      const entry = logged[d] ? makeEntry({ routine_id: "r-wake", date: d, logged_time: logged[d] }) : null;
      return dayWith(d, [makeItem(wake, { entry, completed: !!entry })]);
    }),
  );
  renderWithProviders(<TodayPage />);
  await screen.findByText("Monday, 14 December");
  await userEvent.click(screen.getByRole("button", { name: "Previous day" }));
  await screen.findByText("Sunday, 13 December");
  expect(screen.getByLabelText("Logged time (Wake up)")).toHaveValue("07:10");
  await userEvent.click(screen.getByRole("button", { name: "Previous day" }));
  await screen.findByText("Saturday, 12 December");
  expect(screen.getByLabelText("Logged time (Wake up)")).toHaveValue("08:20");
  await userEvent.click(screen.getByRole("button", { name: "Next day" }));
  await screen.findByText("Sunday, 13 December");
  expect(screen.getByLabelText("Logged time (Wake up)")).toHaveValue("07:10");
});

test("weekly goals met section lists those routines", async () => {
  const done = { ...TODAY_FIXTURE.groups[1].items[0], week_progress: { done: 3, target: 3 } };
  server.use(todayHandler({ ...TODAY_FIXTURE, week_goal_met: [done] }));
  renderWithProviders(<TodayPage />);
  const summary = await screen.findByText(/Weekly goals met/);
  expect(summary.closest("details")).not.toHaveAttribute("open");
  expect(within(summary.closest("details")!).getByText("3 of 3 this week")).toBeInTheDocument();
});

test("week strip fills from heatmap", async () => {
  server.use(
    todayHandler(TODAY_FIXTURE),
    http.get("/api/stats/heatmap", ({ request }) => {
      const url = new URL(request.url);
      expect(url.searchParams.get("from")).toBe("2026-12-08");
      expect(url.searchParams.get("to")).toBe("2026-12-14");
      return HttpResponse.json([{ date: "2026-12-13", due: 2, completed: 2, percent: 100 }]);
    }),
  );
  renderWithProviders(<TodayPage />);
  expect(await screen.findByLabelText("2026-12-13: 100%")).toBeInTheDocument();
});
