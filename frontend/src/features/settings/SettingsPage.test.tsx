import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { captureWrites } from "../../test/fixtures";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { SettingsPage } from "./SettingsPage";
import { setupSettingsApi } from "./settingsTestUtils";

test("timezone change saves", async () => {
  const patches = setupSettingsApi();
  renderWithProviders(<SettingsPage />);
  await userEvent.selectOptions(await screen.findByLabelText("Timezone"), "Europe/London");
  await waitFor(() => expect(patches).toEqual([{ timezone: "Europe/London" }]));
});

test("display name saves", async () => {
  const patches = setupSettingsApi();
  renderWithProviders(<SettingsPage />);
  const input = await screen.findByLabelText("Display name");
  await userEvent.clear(input);
  await userEvent.type(input, "Kai");
  await userEvent.click(screen.getByRole("button", { name: "Save name" }));
  await waitFor(() => expect(patches).toEqual([{ display_name: "Kai" }]));
});

test("sign out all devices asks first", async () => {
  setupSettingsApi();
  const bodies = captureWrites("post", "/api/auth/revoke-all", () => HttpResponse.json({ revoked: 2 }));
  renderWithProviders(<SettingsPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Sign out all devices" }));
  expect(bodies).toHaveLength(0);
  await userEvent.click(screen.getByRole("button", { name: "Confirm sign out all" }));
  await waitFor(() => expect(bodies).toHaveLength(1));
});

test("devices list marks this device", async () => {
  setupSettingsApi();
  renderWithProviders(<SettingsPage />);
  const phone = (await screen.findByText("Phone")).closest("li")!;
  expect(within(phone).getByText("This device")).toBeInTheDocument();
  expect(within(screen.getByText("Laptop").closest("li")!).queryByText("This device")).toBeNull();
});

test("export links", async () => {
  setupSettingsApi();
  renderWithProviders(<SettingsPage />);
  expect(await screen.findByRole("link", { name: /JSON/ })).toHaveAttribute("href", "/api/export.json");
  expect(screen.getByRole("link", { name: /CSV/ })).toHaveAttribute("href", "/api/export/entries.csv");
});

test("change PIN requires matching confirmation, then saves", async () => {
  setupSettingsApi();
  const bodies = captureWrites("put", "/api/auth/pin", () => new HttpResponse(null, { status: 204 }));
  renderWithProviders(<SettingsPage />);
  await userEvent.type(await screen.findByLabelText("Current PIN"), "123456");
  await userEvent.type(screen.getByLabelText("New PIN"), "654321");
  await userEvent.type(screen.getByLabelText("Confirm new PIN"), "654322");
  await userEvent.click(screen.getByRole("button", { name: "Change PIN" }));
  expect(await screen.findByText("New PINs don't match")).toBeInTheDocument();
  expect(bodies).toHaveLength(0);
  await userEvent.clear(screen.getByLabelText("Confirm new PIN"));
  await userEvent.type(screen.getByLabelText("Confirm new PIN"), "654321");
  await userEvent.click(screen.getByRole("button", { name: "Change PIN" }));
  await waitFor(() => expect(bodies).toEqual([{ current_pin: "123456", new_pin: "654321" }]));
});

test("wrong current PIN shows an error", async () => {
  setupSettingsApi();
  server.use(
    http.put("/api/auth/pin", () =>
      HttpResponse.json({ error: { code: "wrong_pin", message: "x" } }, { status: 401 }),
    ),
  );
  renderWithProviders(<SettingsPage />);
  await userEvent.type(await screen.findByLabelText("Current PIN"), "123456");
  await userEvent.type(screen.getByLabelText("New PIN"), "654321");
  await userEvent.type(screen.getByLabelText("Confirm new PIN"), "654321");
  await userEvent.click(screen.getByRole("button", { name: "Change PIN" }));
  expect(await screen.findByText("Current PIN is wrong")).toBeInTheDocument();
});

test("adds a category and shows duplicate error", async () => {
  setupSettingsApi();
  const bodies = captureWrites("post", "/api/categories", () =>
    HttpResponse.json({ error: { code: "duplicate_name", message: "x" } }, { status: 409 }),
  );
  renderWithProviders(<SettingsPage />);
  await userEvent.type(await screen.findByLabelText("New category name"), "Health");
  await userEvent.click(screen.getByRole("button", { name: "Add category" }));
  await waitFor(() => expect(bodies).toHaveLength(1));
  expect(bodies[0]).toMatchObject({ name: "Health" });
  expect(await screen.findByText("A category with that name already exists")).toBeInTheDocument();
});

test("deleting a category asks first", async () => {
  setupSettingsApi();
  let deleted = 0;
  server.use(
    http.delete("/api/categories/c1", () => {
      deleted++;
      return new HttpResponse(null, { status: 204 });
    }),
  );
  renderWithProviders(<SettingsPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Delete Health" }));
  expect(deleted).toBe(0);
  await userEvent.click(screen.getByRole("button", { name: "Confirm delete Health" }));
  await waitFor(() => expect(deleted).toBe(1));
});

test("reminders toggle, daily summary and test notification", async () => {
  const patches = setupSettingsApi();
  const tests = captureWrites("post", "/api/push/test", () => HttpResponse.json({ sent: 1, removed: 0, failed: 0 }));
  renderWithProviders(<SettingsPage />);
  await userEvent.click(await screen.findByRole("checkbox", { name: "Routine reminders" }));
  await waitFor(() => expect(patches).toEqual([{ reminders_enabled: true }]));
  await userEvent.click(screen.getByRole("checkbox", { name: "Daily summary" }));
  await waitFor(() => expect(patches).toContainEqual({ daily_summary_time: "20:00" }));
  await userEvent.click(screen.getByRole("button", { name: "Send test" }));
  await waitFor(() => expect(tests).toHaveLength(1));
  expect(await screen.findByText("Test sent")).toBeInTheDocument();
});
