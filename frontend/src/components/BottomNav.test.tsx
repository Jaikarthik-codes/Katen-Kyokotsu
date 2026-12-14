import { screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { renderWithProviders } from "../test/render";
import { BottomNav } from "./BottomNav";

test("bottom nav marks current page", () => {
  renderWithProviders(<BottomNav />, { route: "/stats" });
  expect(screen.getAllByRole("link").map((a) => a.textContent)).toEqual(["Today", "Stats", "Coach", "Journal", "Settings"]);
  expect(screen.getByRole("link", { name: "Stats" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("link", { name: "Today" })).not.toHaveAttribute("aria-current");
});
