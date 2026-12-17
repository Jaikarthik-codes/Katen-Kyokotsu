import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import { server } from "../../test/server";
import { renderWithProviders } from "../../test/render";
import { RoutineForm } from "./RoutineForm";
import { RoutineEditorPage } from "./RoutineEditorPage";
import styles from "./routines.module.css";

const CATS = [{ id: "c1", name: "Health", color: "#fff", icon: "heart", position: 0 }];
beforeEach(() => server.use(http.get("/api/categories", () => HttpResponse.json(CATS))));

test("form shows count fields and submits clean body", async () => {
  const onSubmit = vi.fn();
  renderWithProviders(<RoutineForm onSubmit={onSubmit} />);
  await userEvent.type(screen.getByLabelText("Name"), "Drink water");
  await userEvent.click(screen.getByRole("radio", { name: "Count" }));
  await userEvent.type(screen.getByLabelText("Target"), "8");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onSubmit).toHaveBeenCalledWith(
    expect.objectContaining({ name: "Drink water", type: "count", target_count: 8, target_minutes: null }),
  );
});

test("invalid form shows errors and does not submit", async () => {
  const onSubmit = vi.fn();
  renderWithProviders(<RoutineForm onSubmit={onSubmit} />);
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(screen.getByText("Name is required.")).toBeInTheDocument();
  expect(onSubmit).not.toHaveBeenCalled();
});

test("chosen days send weekdays with Monday = 0", async () => {
  const onSubmit = vi.fn();
  renderWithProviders(<RoutineForm onSubmit={onSubmit} />);
  await userEvent.type(screen.getByLabelText("Name"), "Gym");
  await userEvent.click(screen.getByRole("radio", { name: "Chosen days" }));
  await userEvent.click(screen.getByRole("button", { name: "Mon" }));
  await userEvent.click(screen.getByRole("button", { name: "Sun" }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onSubmit).toHaveBeenCalledWith(
    expect.objectContaining({ schedule_type: "weekdays", weekdays: [0, 6], times_per_week: null }),
  );
});

test("server validation details land on fields", async () => {
  renderWithProviders(
    <RoutineForm
      onSubmit={() => {}}
      serverErrors={{ name: "String should have at most 80 characters" }}
    />,
  );
  expect(screen.getByText("String should have at most 80 characters")).toBeInTheDocument();
});

test("description is capped at the backend's 500 characters and shows its errors", async () => {
  renderWithProviders(
    <RoutineForm onSubmit={() => {}} serverErrors={{ description: "String should have at most 500 characters" }} />,
  );
  expect(screen.getByRole("textbox", { name: /^Description/ })).toHaveAttribute("maxlength", "500");
  expect(screen.getByText("String should have at most 500 characters")).toBeInTheDocument();
});

test("editor's Cancel link uses the 44px link style and the page adds no second .page wrapper", async () => {
  renderWithProviders(<RoutineEditorPage />, { route: "/routines/new" });
  expect(screen.getByRole("link", { name: "Cancel" })).toHaveClass(styles.link);
  expect(screen.getByRole("main")).not.toHaveClass("page");
  await screen.findByRole("option", { name: "Health" });
});

test("editor load error offers a 44px link back to the list", async () => {
  server.use(
    http.get("/api/routines/r1", () => HttpResponse.json({ error: { code: "not_found", message: "x" } }, { status: 404 })),
  );
  renderWithProviders(
    <Routes>
      <Route path="/routines/:id/edit" element={<RoutineEditorPage />} />
    </Routes>,
    { route: "/routines/r1/edit" },
  );
  expect(await screen.findByRole("link", { name: "Back to routines" })).toHaveClass(styles.link);
  expect(screen.getByRole("main")).not.toHaveClass("page");
});

test("quick add pre-fills the form", async () => {
  server.use(
    http.post("/api/ai/quick-add", async ({ request }) => {
      expect(await request.json()).toEqual({ text: "8 glasses of water daily" });
      return HttpResponse.json({
        name: "Drink water",
        type: "count",
        target_count: 8,
        unit: "glasses",
        schedule_type: "daily",
        time_of_day: "anytime",
        icon: "droplet",
        category_name: "health",
        why: "hydration",
      });
    }),
  );
  renderWithProviders(<RoutineEditorPage />, { route: "/routines/new" });
  await userEvent.type(screen.getByLabelText("Describe it"), "8 glasses of water daily");
  await userEvent.click(screen.getByRole("button", { name: "Fill with AI" }));
  await waitFor(() => expect(screen.getByLabelText("Name")).toHaveValue("Drink water"));
  expect(screen.getByLabelText("Target")).toHaveValue(8);
  await waitFor(() => expect(screen.getByLabelText("Category")).toHaveValue("c1"));
});

test.each([
  [503, "ai_unavailable", "AI is unavailable right now."],
  [429, "ai_daily_limit", "Daily AI limit reached."],
  [422, "ai_unparseable", "Couldn't understand that — try rephrasing."],
])("quick add error %s shows message", async (status, code, message) => {
  server.use(http.post("/api/ai/quick-add", () => HttpResponse.json({ error: { code, message: "x" } }, { status })));
  renderWithProviders(<RoutineEditorPage />, { route: "/routines/new" });
  await userEvent.type(screen.getByLabelText("Describe it"), "something");
  await userEvent.click(screen.getByRole("button", { name: "Fill with AI" }));
  expect(await screen.findByText(message)).toBeInTheDocument();
});
