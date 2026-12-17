import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { captureWrites, SETTINGS_FIXTURE } from "../../test/fixtures";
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
  await waitFor(() => expect(patches).toContainEqual({ daily_summary_time: "21:30" }));
  await userEvent.click(screen.getByRole("button", { name: "Send test" }));
  await waitFor(() => expect(tests).toHaveLength(1));
  expect(await screen.findByText("Test sent")).toBeInTheDocument();
});

test("daily summary time saves once, with the final value, when the field is left", async () => {
  const patches = setupSettingsApi({ ...SETTINGS_FIXTURE, daily_summary_time: "21:30:00" }, { patchDelayMs: 50 });
  renderWithProviders(<SettingsPage />);
  const input = await screen.findByLabelText("Daily summary time");
  expect(input).toHaveValue("21:30");
  await userEvent.click(input);
  // A time field reports every intermediate value while it is being edited.
  fireEvent.change(input, { target: { value: "02:30" } });
  fireEvent.change(input, { target: { value: "07:30" } });
  fireEvent.change(input, { target: { value: "07:45" } });
  expect(input).toHaveValue("07:45");
  expect(patches).toEqual([]);
  await userEvent.tab();
  // Read-only, not disabled, while saving: a disabled field would drop keyboard focus.
  await waitFor(() => expect(screen.getByLabelText("Daily summary time")).toHaveAttribute("readonly"));
  expect(screen.getByLabelText("Daily summary time")).toBeEnabled();
  await waitFor(() => expect(screen.getByLabelText("Daily summary time")).not.toHaveAttribute("readonly"));
  expect(patches).toEqual([{ daily_summary_time: "07:45" }]);
  expect(screen.getByLabelText("Daily summary time")).toHaveValue("07:45");
});

test("Enter in the summary time saves once and keeps focus in the field", async () => {
  const patches = setupSettingsApi({ ...SETTINGS_FIXTURE, daily_summary_time: "21:30:00" }, { patchDelayMs: 50 });
  renderWithProviders(<SettingsPage />);
  const input = await screen.findByLabelText("Daily summary time");
  await userEvent.click(input);
  fireEvent.change(input, { target: { value: "06:45" } });
  await userEvent.keyboard("{Enter}");
  expect(input).toHaveFocus();
  await waitFor(() => expect(input).toHaveAttribute("readonly"));
  expect(input).toHaveFocus();
  await waitFor(() => expect(input).not.toHaveAttribute("readonly"));
  // Still the same, focused element after the save.
  expect(input).toBeInTheDocument();
  expect(input).toHaveFocus();
  expect(input).toHaveValue("06:45");
  expect(patches).toEqual([{ daily_summary_time: "06:45" }]);
  // Leaving the field afterwards doesn't save again.
  await userEvent.tab();
  expect(patches).toEqual([{ daily_summary_time: "06:45" }]);
});

test("a failed summary time save puts the saved time back", async () => {
  setupSettingsApi({ ...SETTINGS_FIXTURE, daily_summary_time: "21:30:00" });
  server.use(http.patch("/api/settings", () => HttpResponse.error()));
  renderWithProviders(<SettingsPage />);
  const input = await screen.findByLabelText("Daily summary time");
  await userEvent.click(input);
  fireEvent.change(input, { target: { value: "06:15" } });
  await userEvent.tab();
  expect(await screen.findByText("Couldn't save. Check your connection.")).toBeInTheDocument();
  expect(screen.getByLabelText("Daily summary time")).toHaveValue("21:30");
});

test("a checkbox tapped right after leaving the summary time doesn't stop later time edits from saving", async () => {
  const patches = setupSettingsApi({ ...SETTINGS_FIXTURE, daily_summary_time: "21:30:00" });
  renderWithProviders(<SettingsPage />);
  const time = await screen.findByLabelText("Daily summary time");
  fireEvent.change(time, { target: { value: "19:45" } });
  // A touch tap leaves the field (which saves it) and clicks the checkbox in the same task.
  fireEvent.blur(time);
  fireEvent.click(screen.getByRole("checkbox", { name: "Routine reminders" }));
  await waitFor(() => expect(patches).toHaveLength(2));
  expect(patches).toContainEqual({ daily_summary_time: "19:45" });
  expect(patches).toContainEqual({ reminders_enabled: true });
  await waitFor(() => expect(screen.getByLabelText("Daily summary time")).not.toHaveAttribute("readonly"));
  const again = screen.getByLabelText("Daily summary time");
  fireEvent.change(again, { target: { value: "20:15" } });
  fireEvent.blur(again);
  await waitFor(() => expect(patches).toContainEqual({ daily_summary_time: "20:15" }));
  expect(patches).toHaveLength(3);
});

test("leaving the summary time while its Enter save is still running doesn't save twice", async () => {
  const patches = setupSettingsApi({ ...SETTINGS_FIXTURE, daily_summary_time: "21:30:00" }, { patchDelayMs: 200 });
  renderWithProviders(<SettingsPage />);
  const input = await screen.findByLabelText("Daily summary time");
  await userEvent.click(input);
  fireEvent.change(input, { target: { value: "06:45" } });
  await userEvent.keyboard("{Enter}");
  await waitFor(() => expect(input).toHaveAttribute("readonly"));
  // Tab away while the PATCH is still running.
  await userEvent.tab();
  await waitFor(() => expect(input).not.toHaveAttribute("readonly"));
  expect(patches).toEqual([{ daily_summary_time: "06:45" }]);
});
