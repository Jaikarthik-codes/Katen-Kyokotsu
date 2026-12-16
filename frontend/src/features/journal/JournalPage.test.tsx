import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import type { Journal } from "../../api/types";
import { TODAY_FIXTURE } from "../../test/fixtures";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { JournalPage } from "./JournalPage";

const SAVED: Journal = { date: "2026-12-14", mood: 4, energy: null, sleep_hours: 7.5, note: "Slept well" };

function setup(entry: typeof SAVED | null, bodies: unknown[] = [], newBadges: unknown[] = []) {
  server.use(
    http.get("/api/today", () => HttpResponse.json(TODAY_FIXTURE)),
    http.get("/api/journal/:date", () =>
      entry
        ? HttpResponse.json(entry)
        : HttpResponse.json({ error: { code: "journal_not_found", message: "none" } }, { status: 404 }),
    ),
    http.get("/api/journal", () => HttpResponse.json(entry ? [entry] : [])),
    http.put("/api/journal/:date", async ({ request, params }) => {
      const body = (await request.json()) as Record<string, unknown>;
      bodies.push(body);
      return HttpResponse.json({ date: params.date, ...body, new_badges: newBadges });
    }),
  );
  return bodies;
}

test("loads saved entry", async () => {
  setup(SAVED);
  renderWithProviders(<JournalPage />);
  expect(await screen.findByRole("radio", { name: "Good", checked: true })).toBeInTheDocument();
  expect(screen.getByLabelText("Sleep hours")).toHaveTextContent("7.5");
  expect(screen.getByLabelText("Note")).toHaveValue("Slept well");
  expect(screen.getByText("10/2000")).toBeInTheDocument();
});

test("no entry shows empty form", async () => {
  setup(null);
  renderWithProviders(<JournalPage />);
  await screen.findByRole("radio", { name: "Great" });
  expect(screen.queryByRole("radio", { checked: true })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Note")).toHaveValue("");
});

test("save sends body", async () => {
  const bodies = setup({ ...SAVED, mood: null, sleep_hours: 7, note: "" });
  renderWithProviders(<JournalPage />);
  await screen.findByRole("radio", { name: "Great" });
  await waitFor(() => expect(screen.getByLabelText("Sleep hours")).toHaveTextContent("7"));
  await userEvent.click(screen.getByRole("radio", { name: "Great" }));
  await userEvent.click(screen.getByRole("button", { name: "Increase sleep" }));
  await userEvent.click(screen.getByRole("button", { name: "Increase sleep" }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(bodies).toHaveLength(1));
  expect(bodies[0]).toEqual({ mood: 5, energy: null, sleep_hours: 8, note: "" });
});

test("new badges show a toast", async () => {
  setup(null, [], [{ code: "journal_streak_7", routine_id: null, routine_name: null, earned_at: "2026-12-14T00:00:00Z" }]);
  renderWithProviders(<JournalPage />);
  await userEvent.click(await screen.findByRole("radio", { name: "Good" }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("7 days of journaling")).toBeInTheDocument();
});

test("previous day loads that date", async () => {
  const dates: string[] = [];
  setup(null);
  server.use(
    http.get("/api/journal/:date", ({ params }) => {
      dates.push(String(params.date));
      return HttpResponse.json({ error: { code: "journal_not_found", message: "none" } }, { status: 404 });
    }),
  );
  renderWithProviders(<JournalPage />);
  await screen.findByRole("radio", { name: "Great" });
  await userEvent.click(screen.getByRole("button", { name: "Previous day" }));
  await waitFor(() => expect(dates).toContain("2026-12-13"));
});

test("switching days keeps the shown entry until the other day loads, then shows that day's", async () => {
  setup(SAVED);
  server.use(
    http.get("/api/journal", () => HttpResponse.json([])),
    http.get("/api/journal/:date", async ({ params }) => {
      if (params.date !== "2026-12-13") return HttpResponse.json(SAVED);
      await delay(50);
      return HttpResponse.json({ date: "2026-12-13", mood: 2, energy: null, sleep_hours: null, note: "Rough day" });
    }),
  );
  renderWithProviders(<JournalPage />);
  expect(await screen.findByLabelText("Note")).toHaveValue("Slept well");
  await userEvent.click(screen.getByRole("button", { name: "Previous day" }));
  expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  const header = () => within(screen.getByRole("heading", { name: "Journal" }).parentElement!);
  expect(header().getByText("Monday, 14 December")).toBeInTheDocument();
  expect(screen.getByLabelText("Note")).toHaveValue("Slept well");
  expect(await header().findByText("Sunday, 13 December")).toBeInTheDocument();
  expect(screen.getByLabelText("Note")).toHaveValue("Rough day");
  expect(screen.getByRole("radio", { name: "Bad", checked: true })).toBeInTheDocument();
});
