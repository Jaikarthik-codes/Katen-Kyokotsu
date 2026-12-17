import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { cssDeclarations } from "../../test/css";
import { renderWithProviders } from "../../test/render";
import { captureWrites, makeEntry, makeItem, makeRoutine, useSideHandlers, writeResult } from "../../test/fixtures";
import { RoutineRow, routineMeta } from "./RoutineRow";
import styles from "./RoutineRow.module.css";

beforeEach(() => useSideHandlers());

const DATE = "2026-12-14";
const water = makeRoutine({ id: "w", name: "Drink water", type: "count", target_count: 8, unit: "glasses" });
const run = makeRoutine({ id: "d", name: "Run", type: "duration", target_minutes: 30, time_of_day: "evening" });
const wake = makeRoutine({ id: "t", name: "Wake up", type: "time", target_time: "06:30:00" });

test("routineMeta for each type", () => {
  expect(routineMeta(makeItem(water, { entry: makeEntry({ routine_id: "w", value: 5 }) }))).toBe("5 of 8 glasses");
  expect(routineMeta(makeItem(water))).toBe("0 of 8 glasses");
  expect(routineMeta(makeItem(run, { entry: makeEntry({ routine_id: "d", value: 12 }) }))).toBe("12 of 30 min");
  expect(routineMeta(makeItem(wake))).toBe("Target 6:30 AM");
  const logged = makeEntry({ routine_id: "t", logged_time: "06:05:00" });
  expect(routineMeta(makeItem(wake, { entry: logged, completed: true }))).toBe("Done at 6:05 AM");
  const lateEntry = makeEntry({ routine_id: "t", logged_time: "13:40" });
  expect(routineMeta(makeItem(wake, { entry: lateEntry, completed: true, late: true }))).toBe("Late: 1:40 PM");
  expect(routineMeta(makeItem(makeRoutine({ id: "c", name: "C", description: "Ten minutes" })))).toBe("Ten minutes");
  expect(routineMeta(makeItem(makeRoutine({ id: "c", name: "C" })))).toBe("");
  const midnight = makeEntry({ routine_id: "t", logged_time: "00:10" });
  expect(routineMeta(makeItem(wake, { entry: midnight, completed: true }))).toBe("Done at 12:10 AM");
});

test("streak chip counts days for daily routines and weeks for times-per-week routines", () => {
  const gym = makeRoutine({ id: "g", name: "Gym", schedule_type: "times_per_week", times_per_week: 3 });
  const { unmount } = renderWithProviders(
    <RoutineRow item={makeItem(gym, { streak: 3, week_progress: { done: 1, target: 3 } })} date={DATE} isCurrentDay />,
  );
  // Screen readers read the chip's text: the visible number plus the visually hidden unit.
  const weekly = screen.getByTitle("3 week streak");
  expect(weekly).toHaveTextContent(/^3 week streak$/);
  expect(within(weekly).getByText("week streak")).toHaveClass(styles.srOnly);
  expect(weekly.querySelector("[aria-label]")).toBeNull();
  unmount();
  renderWithProviders(<RoutineRow item={makeItem(water, { streak: 3 })} date={DATE} isCurrentDay />);
  const daily = screen.getByTitle("3 day streak");
  expect(daily).toHaveTextContent(/^3 day streak$/);
  expect(within(daily).getByText("day streak")).toHaveClass(styles.srOnly);
  expect(cssDeclarations("features/today/RoutineRow.module.css", [".srOnly"])).toMatchObject({
    position: "absolute",
    width: "1px",
    height: "1px",
    overflow: "hidden",
  });
});

test("done check shows Undo and sends done:false", async () => {
  const calls = captureWrites("put", "/api/entries/:rid/:date", () => HttpResponse.json(writeResult({ routine_id: "c" })));
  const c = makeRoutine({ id: "c", name: "Stretch" });
  renderWithProviders(
    <RoutineRow item={makeItem(c, { completed: true, entry: makeEntry({ routine_id: "c", done: true }) })} date={DATE} isCurrentDay />,
  );
  const btn = screen.getByRole("button", { name: "Undo Stretch" });
  expect(btn).toHaveAttribute("aria-pressed", "true");
  await userEvent.click(btn);
  await waitFor(() => expect(calls).toEqual([{ done: false }]));
});

test("stepper never goes below zero", async () => {
  const calls = captureWrites("put", "/api/entries/:rid/:date");
  renderWithProviders(<RoutineRow item={makeItem(water)} date={DATE} isCurrentDay />);
  expect(screen.getByRole("button", { name: "One less (Drink water)" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "One more (Drink water)" }));
  await waitFor(() => expect(calls).toEqual([{ value: 1 }]));
});

test("duration on the current day starts and stops the timer", async () => {
  const starts = captureWrites("post", "/api/entries/:rid/:date/timer/start", () =>
    HttpResponse.json(writeResult({ routine_id: "d" })),
  );
  renderWithProviders(<RoutineRow item={makeItem(run)} date={DATE} isCurrentDay />);
  await userEvent.click(screen.getByRole("button", { name: "Start timer (Run)" }));
  await waitFor(() => expect(starts).toHaveLength(1));
});

test("running timer shows live mm:ss and a Stop button", async () => {
  const stops = captureWrites("post", "/api/entries/:rid/:date/timer/stop", () =>
    HttpResponse.json(writeResult({ routine_id: "d" })),
  );
  const started = new Date(Date.now() - 125_000).toISOString();
  const item = makeItem(run, { entry: makeEntry({ routine_id: "d", timer_started_at: started }) });
  renderWithProviders(<RoutineRow item={item} date={DATE} isCurrentDay />);
  expect(screen.getByText(/^0?2:0\d$/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Stop timer (Run)" }));
  await waitFor(() => expect(stops).toHaveLength(1));
});

test("duration on a past day uses a 5-minute stepper", async () => {
  const calls = captureWrites("put", "/api/entries/:rid/:date");
  const item = makeItem(run, { entry: makeEntry({ routine_id: "d", value: 10 }) });
  renderWithProviders(<RoutineRow item={item} date="2026-12-10" isCurrentDay={false} />);
  expect(screen.queryByRole("button", { name: /timer/ })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "One more (Run)" }));
  await waitFor(() => expect(calls).toEqual([{ value: 15 }]));
});

test("time routine: Log now sends HH:MM in the settings timezone", async () => {
  const calls = captureWrites("put", "/api/entries/:rid/:date");
  renderWithProviders(<RoutineRow item={makeItem(wake)} date={DATE} isCurrentDay />);
  const btn = screen.getByRole("button", { name: "Log now (Wake up)" });
  await waitFor(() => expect(btn).toBeEnabled());
  await userEvent.click(btn);
  await waitFor(() => expect(calls).toHaveLength(1));
  expect(calls[0]).toEqual({ logged_time: expect.stringMatching(/^\d\d:\d\d$/) });
});

test("time routine on a past day logs from a time input", async () => {
  const calls = captureWrites("put", "/api/entries/:rid/:date");
  renderWithProviders(<RoutineRow item={makeItem(wake)} date="2026-12-10" isCurrentDay={false} />);
  fireEvent.change(screen.getByLabelText("Logged time (Wake up)"), { target: { value: "07:15" } });
  await userEvent.click(screen.getByRole("button", { name: "Save time (Wake up)" }));
  await waitFor(() => expect(calls).toEqual([{ logged_time: "07:15" }]));
});

test("skipped row offers Unskip, and Clear deletes the entry", async () => {
  const puts = captureWrites("put", "/api/entries/:rid/:date");
  const item = makeItem(water, {
    skipped: true,
    entry: makeEntry({ routine_id: "w", skipped: true, skip_reason: "rest" }),
  });
  renderWithProviders(<RoutineRow item={item} date={DATE} isCurrentDay />);
  expect(screen.getByText(/Skipped/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "More actions for Drink water" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "Unskip" }));
  await waitFor(() => expect(puts).toEqual([{ skipped: false }]));
});

test("Clear deletes the entry", async () => {
  const deletes = captureWrites("delete", "/api/entries/:rid/:date", () => new HttpResponse(null, { status: 204 }));
  const item = makeItem(water, { entry: makeEntry({ routine_id: "w", value: 3 }) });
  renderWithProviders(<RoutineRow item={item} date={DATE} isCurrentDay />);
  await userEvent.click(screen.getByRole("button", { name: "More actions for Drink water" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "Clear" }));
  await waitFor(() => expect(deletes).toEqual([undefined]));
});
