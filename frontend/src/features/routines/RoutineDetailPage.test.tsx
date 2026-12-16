import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { Route, Routes } from "react-router-dom";
import { expect, test } from "vitest";
import type { HeatState, RoutineStats } from "../../api/types";
import { addDays } from "../../lib/dates";
import { cssDeclarations } from "../../test/css";
import { makeRoutine } from "../../test/fixtures";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { RoutineDetailPage } from "./RoutineDetailPage";
import styles from "./routines.module.css";

const ROUTINE = makeRoutine({ id: "r1", name: "Meditate", description: "Ten quiet minutes" });
const STATES: HeatState[] = ["completed", "late", "missed", "skipped", "not_due"];
// As the backend sends it: completion_rate_30d is a whole percent (0-100), the heatmap covers 365 days.
const STATS: RoutineStats = {
  routine_id: "r1",
  current_streak: 5,
  best_streak: 12,
  completion_rate_30d: 80,
  total_completions: 140,
  heatmap: Array.from({ length: 365 }, (_, i) => ({ date: addDays("2025-12-15", i), state: STATES[i % STATES.length] })),
};

function renderDetail(routine: () => Response = () => HttpResponse.json(ROUTINE)) {
  server.use(
    http.get("/api/routines/r1", routine),
    http.get("/api/stats/routines/r1", () => HttpResponse.json(STATS)),
  );
  return renderWithProviders(
    <Routes>
      <Route path="/routines/:id" element={<RoutineDetailPage />} />
    </Routes>,
    { route: "/routines/r1" },
  );
}

const valueOf = (term: string) => screen.getByText(term).nextElementSibling;

test("shows the 30-day rate as sent, streaks, totals and a year of heatmap cells", async () => {
  renderDetail();
  expect(await screen.findByText("80%")).toBeInTheDocument();
  expect(valueOf("Last 30 days")).toHaveTextContent(/^80%$/);
  expect(valueOf("Current streak")).toHaveTextContent(/^5$/);
  expect(valueOf("Best streak")).toHaveTextContent(/^12$/);
  expect(valueOf("Total completions")).toHaveTextContent(/^140$/);
  expect(screen.getByRole("img", { name: /^Last 365 days/ }).querySelectorAll("rect")).toHaveLength(365);
});

test("standalone links use the 44px link style and the page adds no second .page wrapper", async () => {
  renderDetail();
  expect(await screen.findByRole("link", { name: "Routines" })).toHaveClass(styles.link);
  expect(screen.getByRole("main")).not.toHaveClass("page");
  expect(cssDeclarations("features/routines/routines.module.css", [".link"])).toMatchObject({
    display: "inline-flex",
    "min-height": "44px",
  });
});

test("load error offers a 44px link back to the list", async () => {
  renderDetail(() => HttpResponse.json({ error: { code: "not_found", message: "x" } }, { status: 404 }));
  expect(await screen.findByRole("link", { name: "Back to routines" })).toHaveClass(styles.link);
  expect(screen.getByRole("main")).not.toHaveClass("page");
});
