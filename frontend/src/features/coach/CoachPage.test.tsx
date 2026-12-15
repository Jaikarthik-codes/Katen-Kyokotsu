import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import type { AIReview, Category, RoutineDraft } from "../../api/types";
import { makeRoutine } from "../../test/fixtures";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { CoachPage } from "./CoachPage";

const REVIEWS: AIReview[] = [
  {
    id: "rv2",
    period_start: "2026-12-07",
    period_end: "2026-12-13",
    content: "Went well: meditation\nSlipped: reading\nOne suggestion: <b>read</b> earlier",
    model: "m",
    created_at: "2026-12-14T08:00:00Z",
  },
  {
    id: "rv1",
    period_start: "2026-11-30",
    period_end: "2026-12-06",
    content: "Went well: water",
    model: "m",
    created_at: "2026-12-07T08:00:00Z",
  },
];

const CATS: Category[] = [{ id: "c1", name: "Health", color: "#000", icon: "heart", position: 0 }];

function draft(name: string, over: Partial<RoutineDraft> = {}): RoutineDraft {
  return {
    name,
    type: "check",
    target_count: null,
    unit: null,
    target_minutes: null,
    target_time: null,
    time_of_day: "morning",
    schedule_type: "daily",
    weekdays: null,
    times_per_week: null,
    icon: "circle",
    reminder_time: null,
    description: null,
    category_name: "health",
    why: `Because ${name}`,
    ...over,
  };
}

function setup(reviews: AIReview[] = REVIEWS) {
  server.use(
    http.get("/api/ai/reviews", () => HttpResponse.json(reviews)),
    http.get("/api/categories", () => HttpResponse.json(CATS)),
  );
}

test("lists reviews newest first as paragraphs", async () => {
  setup();
  renderWithProviders(<CoachPage />);
  const items = await screen.findAllByRole("article");
  expect(items).toHaveLength(2);
  expect(within(items[0]).getByText("7–13 Dec")).toBeInTheDocument();
  expect(within(items[1]).getByText("30 Nov–6 Dec")).toBeInTheDocument();
  expect(within(items[0]).getByText("Slipped: reading")).toBeInTheDocument();
  expect(within(items[0]).getByText("One suggestion: <b>read</b> earlier")).toBeInTheDocument();
});

test("generate review prepends it", async () => {
  let list = [REVIEWS[1]];
  server.use(
    http.get("/api/ai/reviews", () => HttpResponse.json(list)),
    http.post("/api/ai/reviews/generate", () => {
      list = REVIEWS;
      return HttpResponse.json(REVIEWS[0], { status: 201 });
    }),
  );
  renderWithProviders(<CoachPage />);
  await screen.findByText("30 Nov–6 Dec");
  await userEvent.click(screen.getByRole("button", { name: "Write last week's review" }));
  expect(await screen.findByText("7–13 Dec")).toBeInTheDocument();
});

test("plan then add selected", async () => {
  setup([]);
  const bodies: Record<string, unknown>[] = [];
  server.use(
    http.post("/api/ai/plan", () =>
      HttpResponse.json({ drafts: [draft("Run", { schedule_type: "weekdays", weekdays: [0, 2] }), draft("Read", { category_name: "Nope" }), draft("Stretch")] }),
    ),
    http.post("/api/routines", async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      bodies.push(body);
      return HttpResponse.json(makeRoutine({ id: `n${bodies.length}`, name: String(body.name) }), { status: 201 });
    }),
  );
  renderWithProviders(<CoachPage />);
  await userEvent.type(screen.getByLabelText("Goal"), "Get fit");
  await userEvent.click(screen.getByRole("button", { name: "Plan" }));
  expect(await screen.findByText("Because Run")).toBeInTheDocument();
  expect(screen.getAllByRole("checkbox")).toHaveLength(3);
  await userEvent.click(screen.getByRole("checkbox", { name: "Stretch" }));
  await userEvent.click(screen.getByRole("button", { name: "Add selected" }));
  expect(await screen.findByText("Added 2 routines")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Go to Today" })).toHaveAttribute("href", "/");
  expect(bodies).toHaveLength(2);
  expect(bodies[0]).toMatchObject({ name: "Run", category_id: "c1", weekdays: [0, 2] });
  expect(bodies[1]).toMatchObject({ name: "Read", category_id: null });
  expect(bodies[0]).not.toHaveProperty("start_date");
  expect(bodies[0]).not.toHaveProperty("why");
  expect(bodies[0]).not.toHaveProperty("category_name");
});

test("AI unavailable message", async () => {
  setup([]);
  server.use(
    http.post("/api/ai/plan", () =>
      HttpResponse.json({ error: { code: "ai_unavailable", message: "x" } }, { status: 503 }),
    ),
  );
  renderWithProviders(<CoachPage />);
  await userEvent.type(screen.getByLabelText("Goal"), "Get fit");
  await userEvent.click(screen.getByRole("button", { name: "Plan" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("AI is unavailable right now.");
});

test("review error uses AI message", async () => {
  setup([]);
  server.use(
    http.post("/api/ai/reviews/generate", () =>
      HttpResponse.json({ error: { code: "ai_daily_limit", message: "x" } }, { status: 429 }),
    ),
  );
  renderWithProviders(<CoachPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Write last week's review" }));
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Daily AI limit reached."));
});

test("partial failure keeps selection state", async () => {
  setup([]);
  const posted: string[] = [];
  let failB = true;
  server.use(
    http.post("/api/ai/plan", () => HttpResponse.json({ drafts: [draft("Run"), draft("Read"), draft("Stretch")] })),
    http.post("/api/routines", async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      posted.push(String(body.name));
      if (body.name === "Read" && failB) {
        return HttpResponse.json({ error: { code: "server", message: "x" } }, { status: 500 });
      }
      return HttpResponse.json(makeRoutine({ id: `n${posted.length}`, name: String(body.name) }), { status: 201 });
    }),
  );
  renderWithProviders(<CoachPage />);
  await userEvent.type(screen.getByLabelText("Goal"), "Get fit");
  await userEvent.click(screen.getByRole("button", { name: "Plan" }));
  await screen.findByText("Because Run");
  await userEvent.click(screen.getByRole("checkbox", { name: "Stretch" }));
  await userEvent.click(screen.getByRole("button", { name: "Add selected" }));
  expect(await screen.findByText("Added 1 routine")).toBeInTheDocument();
  expect(screen.queryByRole("checkbox", { name: "Run" })).not.toBeInTheDocument();
  expect(screen.getByRole("checkbox", { name: "Read" })).toBeChecked();
  expect(screen.getByRole("checkbox", { name: "Stretch" })).not.toBeChecked();
  failB = false;
  posted.length = 0;
  await userEvent.click(screen.getByRole("button", { name: "Add selected" }));
  expect(await screen.findByText("Added 1 routine")).toBeInTheDocument();
  expect(posted).toEqual(["Read"]);
  expect(screen.getByRole("checkbox", { name: "Stretch" })).not.toBeChecked();
});

test("incomplete week message", async () => {
  setup([]);
  server.use(
    http.post("/api/ai/reviews/generate", () =>
      HttpResponse.json({ error: { code: "invalid_date", message: "x" } }, { status: 400 }),
    ),
  );
  renderWithProviders(<CoachPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Write last week's review" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Last week isn't over yet — try again after it ends.");
});
