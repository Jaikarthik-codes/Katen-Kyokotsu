import { useQuery } from "@tanstack/react-query";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { afterEach, expect, test } from "vitest";
import { api } from "../../api/client";
import { server } from "../../test/server";
import { renderWithProviders } from "../../test/render";
import { AuthGate } from "./AuthGate";

function errorBody(status: number, code: string, details?: unknown) {
  return HttpResponse.json({ error: { code, message: code, details } }, { status });
}

afterEach(() => window.history.replaceState(null, "", "/"));

test("first run shows setup and unlocks", async () => {
  let pinSet = false;
  let body: unknown;
  server.use(
    http.get("/api/auth/status", async () => {
      // A slow refetch lets AuthGate unmount SetupScreen while the mutation is still settling.
      if (pinSet) await delay(50);
      return HttpResponse.json({ pin_set: pinSet, unlocked: pinSet });
    }),
    http.post("/api/auth/setup", async ({ request }) => {
      body = await request.json();
      pinSet = true;
      return HttpResponse.json({ pin_set: true, unlocked: true });
    }),
  );
  window.history.replaceState(null, "", "/?setup=abc");
  expect(window.location.search).toBe("?setup=abc");
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>, { route: "/?setup=abc" });
  await user.type(await screen.findByLabelText("PIN"), "246810");
  await user.type(screen.getByLabelText("Confirm PIN"), "246810");
  await user.click(screen.getByRole("button", { name: "Set PIN" }));
  expect(await screen.findByText("APP")).toBeInTheDocument();
  expect(body).toEqual({ setup_token: "abc", pin: "246810" });
  expect(window.location.search).toBe("");
});

test("setup without a link token explains what to do", async () => {
  server.use(http.get("/api/auth/status", () => HttpResponse.json({ pin_set: false, unlocked: false })));
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>);
  expect(await screen.findByText("Open the setup link you were given.")).toBeInTheDocument();
});

test("setup requires matching PINs", async () => {
  let posted = false;
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: false, unlocked: false })),
    http.post("/api/auth/setup", () => {
      posted = true;
      return HttpResponse.json({ pin_set: true, unlocked: true });
    }),
  );
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>, { route: "/?setup=abc" });
  await user.type(await screen.findByLabelText("PIN"), "246810");
  await user.type(screen.getByLabelText("Confirm PIN"), "246811");
  await user.click(screen.getByRole("button", { name: "Set PIN" }));
  expect(await screen.findByText("PINs don't match")).toBeInTheDocument();
  expect(posted).toBe(false);
});

test("wrong PIN message", async () => {
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: true, unlocked: false })),
    http.post("/api/auth/unlock", () => errorBody(401, "wrong_pin", { attempts_left: 4 })),
  );
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>);
  await user.type(await screen.findByLabelText("PIN"), "111111");
  await user.click(screen.getByRole("button", { name: "Unlock" }));
  expect(await screen.findByText("Wrong PIN. 4 tries left.")).toBeInTheDocument();
});

test("the wrong PIN that uses up the last try shows the lockout message, not '0 tries left'", async () => {
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: true, unlocked: false })),
    http.post("/api/auth/unlock", () => errorBody(401, "wrong_pin", { attempts_left: 0 })),
  );
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>);
  await user.type(await screen.findByLabelText("PIN"), "111111");
  await user.click(screen.getByRole("button", { name: "Unlock" }));
  expect(await screen.findByText("Too many tries. Try again later.")).toBeInTheDocument();
  expect(screen.queryByText(/tries left/)).not.toBeInTheDocument();
});

test("one try left is singular", async () => {
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: true, unlocked: false })),
    http.post("/api/auth/unlock", () => errorBody(401, "wrong_pin", { attempts_left: 1 })),
  );
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>);
  await user.type(await screen.findByLabelText("PIN"), "111111");
  await user.click(screen.getByRole("button", { name: "Unlock" }));
  expect(await screen.findByText("Wrong PIN. 1 try left.")).toBeInTheDocument();
});

test("lockout message", async () => {
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: true, unlocked: false })),
    http.post("/api/auth/unlock", () => errorBody(429, "too_many_attempts", { retry_after_seconds: 840 })),
  );
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>);
  await user.type(await screen.findByLabelText("PIN"), "111111");
  await user.click(screen.getByRole("button", { name: "Unlock" }));
  expect(await screen.findByText("Too many tries. Try again in 14 min.")).toBeInTheDocument();
});

test("unlocking shows the app", async () => {
  let unlocked = false;
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: true, unlocked })),
    http.post("/api/auth/unlock", () => {
      unlocked = true;
      return HttpResponse.json({ pin_set: true, unlocked: true });
    }),
  );
  const user = userEvent.setup();
  renderWithProviders(<AuthGate><p>APP</p></AuthGate>);
  await user.type(await screen.findByLabelText("PIN"), "246810");
  await user.click(screen.getByRole("button", { name: "Unlock" }));
  expect(await screen.findByText("APP")).toBeInTheDocument();
});

function Protected() {
  const q = useQuery({ queryKey: ["routines"], queryFn: () => api.get("/routines") });
  return <p>{q.isError ? "failed" : "APP"}</p>;
}

test("401 during use returns to lock screen", async () => {
  let unlocked = true;
  server.use(
    http.get("/api/auth/status", () => HttpResponse.json({ pin_set: true, unlocked })),
    http.get("/api/routines", () => {
      unlocked = false;
      return errorBody(401, "locked");
    }),
  );
  renderWithProviders(<AuthGate><Protected /></AuthGate>);
  expect(await screen.findByRole("button", { name: "Unlock" })).toBeInTheDocument();
  await waitFor(() => expect(screen.queryByText("APP")).not.toBeInTheDocument());
});
