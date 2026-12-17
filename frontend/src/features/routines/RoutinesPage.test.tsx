import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { server } from "../../test/server";
import { renderWithProviders } from "../../test/render";
import { captureWrites, makeRoutine } from "../../test/fixtures";
import { RoutinesPage } from "./RoutinesPage";

const A = makeRoutine({ id: "a", name: "A", position: 0 });
const B = makeRoutine({ id: "b", name: "B", position: 1 });

function listHandler() {
  return http.get("/api/routines", ({ request }) => {
    const status = new URL(request.url).searchParams.get("status");
    return HttpResponse.json(status === "active" ? [A, B] : status === "paused" ? [{ ...B, status: "paused" }] : []);
  });
}

test("move down reorders", async () => {
  let order = [A, B];
  server.use(
    http.get("/api/routines", () => HttpResponse.json(order)),
    http.put("/api/routines/order", async ({ request }) => {
      const { ids } = (await request.json()) as { ids: string[] };
      order = ids.map((id) => order.find((r) => r.id === id)!);
      return new HttpResponse(null, { status: 204 });
    }),
  );
  const bodies: unknown[] = [];
  server.events.on("request:start", async ({ request }) => {
    if (request.method === "PUT") bodies.push(await request.clone().json());
  });
  renderWithProviders(<RoutinesPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Move down A" }));
  await waitFor(() => expect(bodies).toEqual([{ ids: ["b", "a"] }]));
  const items = screen.getAllByRole("listitem");
  expect(items[0]).toHaveTextContent("B");
});

test("first row cannot move up", async () => {
  server.use(listHandler());
  renderWithProviders(<RoutinesPage />);
  expect(await screen.findByRole("button", { name: "Move up A" })).toBeDisabled();
});

test("delete with history explains archive", async () => {
  server.use(
    listHandler(),
    http.delete("/api/routines/a", () =>
      HttpResponse.json({ error: { code: "has_entries", message: "has entries" } }, { status: 409 }),
    ),
  );
  renderWithProviders(<RoutinesPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Delete A" }));
  await userEvent.click(screen.getByRole("button", { name: "Confirm delete A" }));
  expect(await screen.findByText("This routine has history — archive it instead.")).toBeInTheDocument();
});

test("archive posts to the action endpoint", async () => {
  server.use(listHandler());
  const calls = captureWrites("post", "/api/routines/a/archive", () => HttpResponse.json({ ...A, status: "archived" }));
  renderWithProviders(<RoutinesPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Archive A" }));
  await waitFor(() => expect(calls).toHaveLength(1));
});

test("the page adds no second .page wrapper inside the app shell", async () => {
  server.use(listHandler());
  renderWithProviders(<RoutinesPage />);
  await screen.findByRole("button", { name: "Move up A" });
  expect(screen.getByRole("main")).not.toHaveClass("page");
});

test("paused tab lists paused routines with Resume", async () => {
  server.use(listHandler());
  renderWithProviders(<RoutinesPage />);
  await userEvent.click(await screen.findByRole("tab", { name: "Paused" }));
  expect(await screen.findByRole("button", { name: "Resume B" })).toBeInTheDocument();
});
