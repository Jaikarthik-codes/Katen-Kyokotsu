import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { fireEvent } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { renderWithProviders } from "../../test/render";
import { SETTINGS_FIXTURE } from "../../test/fixtures";
import { THEMES } from "../../theme/themes";
import { ThemeSection } from "./ThemeSection";
import { tokensToCustomTheme } from "./useSettings";
import { setupSettingsApi } from "./settingsTestUtils";

afterEach(() => document.documentElement.removeAttribute("style"));

const rootVar = (name: string) => document.documentElement.style.getPropertyValue(name);

test("choosing a theme applies and saves it", async () => {
  const patches = setupSettingsApi();
  renderWithProviders(<ThemeSection />);
  await userEvent.click(await screen.findByRole("radio", { name: "Sunrise" }));
  expect(rootVar("--accent")).toBe("#E85A2C");
  await waitFor(() => expect(patches).toEqual([{ theme: "sunrise" }]));
  expect(screen.getByRole("radio", { name: "Sunrise" })).toBeChecked();
});

test("custom editor previews live and saves", async () => {
  const patches = setupSettingsApi();
  renderWithProviders(<ThemeSection />);
  await userEvent.click(await screen.findByRole("radio", { name: "Custom" }));
  const accent = await screen.findByLabelText("Accent");
  fireEvent.input(accent, { target: { value: "#123456" } });
  expect(rootVar("--accent")).toBe("#123456");
  expect(patches).toEqual([]);

  await userEvent.selectOptions(screen.getByLabelText("Font"), "Poppins");
  fireEvent.change(screen.getByLabelText("Corner radius"), { target: { value: "10" } });
  expect(rootVar("--radius")).toBe("10px");

  await userEvent.click(screen.getByRole("button", { name: "Save custom theme" }));
  await waitFor(() => expect(patches).toHaveLength(1));
  expect(patches[0]).toMatchObject({
    theme: "custom",
    custom_theme: { accent: "#123456", accent_ink: "#0F0F11", font: "Poppins", radius: 10, bg: "#0F0F11" },
  });
});

test("leaving the editor without saving restores the saved theme", async () => {
  setupSettingsApi();
  const { unmount } = renderWithProviders(<ThemeSection />);
  await userEvent.click(await screen.findByRole("radio", { name: "Custom" }));
  fireEvent.input(await screen.findByLabelText("Accent"), { target: { value: "#123456" } });
  unmount();
  expect(rootVar("--accent")).toBe("#FF7A1A");
});

test("a saved custom theme can be edited again", async () => {
  setupSettingsApi({ ...SETTINGS_FIXTURE, theme: "custom", custom_theme: tokensToCustomTheme(THEMES.sunrise) });
  renderWithProviders(<ThemeSection />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit custom theme" }));
  expect(await screen.findByLabelText("Accent")).toHaveValue("#e85a2c");
});
