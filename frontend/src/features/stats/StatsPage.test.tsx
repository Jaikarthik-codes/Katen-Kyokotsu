import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import type { Overview } from "../../api/types";
import { cssDeclarations } from "../../test/css";
import { makeRoutine, makeItem, TODAY_FIXTURE } from "../../test/fixtures";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { StatsPage } from "./StatsPage";

const OVERVIEW: Overview = {
  period: "week",
  start: "2026-12-14",
  end: "2026-12-20",
  days: [
    { date: "2026-12-14", due: 4, completed: 3, percent: 75 },
    { date: "2026-12-15", due: 4, completed: 3, percent: 75 },
  ],
  totals: { due: 8, completed: 6, percent: 75 },
  best_weekday: 0,
  worst_weekday: 4,
};

const GAM = { xp: 250, level: 2, xp_into_level: 50, xp_for_next_level: 200, completions: 12, badges: [] };

function setup() {
  const periods: (string | null)[] = [];
  const med = makeRoutine({ id: "r-med", name: "Meditate" });
  server.use(
    http.get("/api/stats/overview", ({ request }) => {
      const p = new URL(request.url).searchParams.get("period");
      periods.push(p);
      return HttpResponse.json({ ...OVERVIEW, period: p });
    }),
    http.get("/api/stats/heatmap", () =>
      HttpResponse.json([
        { date: "2026-12-13", due: 2, completed: 2, percent: 100 },
        { date: "2026-12-14", due: 2, completed: 1, percent: 50 },
      ]),
    ),
    http.get("/api/today", () => HttpResponse.json({ ...TODAY_FIXTURE, groups: [{ time_of_day: "morning", items: [makeItem(med)] }] })),
    http.get("/api/routines", () => HttpResponse.json([med])),
    http.get("/api/stats/routines/r-med", () =>
      HttpResponse.json({ routine_id: "r-med", current_streak: 5, best_streak: 9, completion_rate_30d: 80, total_completions: 20, heatmap: [] }),
    ),
    http.get("/api/gamification", () => HttpResponse.json(GAM)),
  );
  return periods;
}

test("week totals and weekday names", async () => {
  setup();
  renderWithProviders(<StatsPage />);
  expect(await screen.findByText("75%")).toBeInTheDocument();
  expect(screen.getByText("6 of 8")).toBeInTheDocument();
  expect(screen.getByText("Best day: Monday")).toBeInTheDocument();
  expect(screen.getByText("Hardest day: Friday")).toBeInTheDocument();
});

test("month toggle refetches", async () => {
  const periods = setup();
  renderWithProviders(<StatsPage />);
  await screen.findByText("75%");
  await userEvent.click(screen.getByRole("button", { name: "Month" }));
  await waitFor(() => expect(periods).toContain("month"));
  expect(periods[0]).toBe("week");
});

test("routine streaks are counted in weeks for times-per-week routines", async () => {
  setup();
  const med = makeRoutine({ id: "r-med", name: "Meditate" });
  const gym = makeRoutine({ id: "r-gym", name: "Gym", schedule_type: "times_per_week", times_per_week: 3 });
  server.use(
    http.get("/api/routines", () => HttpResponse.json([med, gym])),
    http.get("/api/stats/routines/r-gym", () =>
      HttpResponse.json({ routine_id: "r-gym", current_streak: 2, best_streak: 4, completion_rate_30d: 60, total_completions: 9, heatmap: [] }),
    ),
  );
  renderWithProviders(<StatsPage />);
  const gymLink = await screen.findByRole("link", { name: /Gym/ });
  await waitFor(() => expect(gymLink).toHaveTextContent("2 week streak"));
  expect(screen.getByRole("link", { name: /Meditate/ })).toHaveTextContent("5 day streak");
  await screen.findByText("First step");
});

test("routine streaks link to detail and badges are listed", async () => {
  setup();
  renderWithProviders(<StatsPage />);
  const link = await screen.findByRole("link", { name: /Meditate/ });
  expect(link).toHaveAttribute("href", "/routines/r-med");
  await waitFor(() => expect(link).toHaveTextContent("5"));
  expect(await screen.findByText("First step")).toBeInTheDocument();
});

test("the page relies on the app shell for padding and width", () => {
  const page = cssDeclarations("features/stats/stats.module.css", [".page"]);
  expect(page).not.toHaveProperty("padding");
  expect(page).not.toHaveProperty("max-width");
});
