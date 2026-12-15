import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { badge } from "../../test/fixtures";
import { renderWithProviders } from "../../test/render";
import { server } from "../../test/server";
import { BadgeGrid } from "./BadgeGrid";
import { LevelCard } from "./LevelCard";

test("level progress bar", async () => {
  server.use(
    http.get("/api/gamification", () =>
      HttpResponse.json({ xp: 250, level: 2, xp_into_level: 50, xp_for_next_level: 200, completions: 3, badges: [] }),
    ),
  );
  renderWithProviders(<LevelCard />);
  const bar = await screen.findByRole("progressbar");
  expect(bar).toHaveAttribute("aria-valuenow", "50");
  expect(bar).toHaveAttribute("aria-valuemax", "200");
  expect(screen.getByText("Level 2")).toBeInTheDocument();
});

test("earned badges shown, unearned dimmed", () => {
  renderWithProviders(<BadgeGrid badges={[badge("streak_7")]} />);
  expect(screen.getByText("7-day streak").closest("li")).toHaveAttribute("data-earned", "true");
  expect(screen.getByText("Perfect day").closest("li")).toHaveAttribute("data-earned", "false");
});
