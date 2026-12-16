import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import { addDays } from "../lib/dates";
import type { HeatState } from "../api/types";
import { Heatmap } from "./Heatmap";

test("heatmap renders one cell per day", () => {
  const cells = Array.from({ length: 365 }, (_, i) => ({
    date: addDays("2026-01-01", i),
    state: (i === 0 ? "completed" : "missed") as HeatState,
  }));
  const { container, getByRole } = render(<Heatmap cells={cells} />);
  const rects = container.querySelectorAll("rect");
  expect(rects).toHaveLength(365);
  expect(rects[0].querySelector("title")?.textContent).toBe("2026-01-01: completed");
  expect(getByRole("img").getAttribute("aria-label")).toMatch(/1 completed/);
});

test("cells are placed on Monday-first rows", () => {
  // 2026-12-14 is a Monday (row 0), 2026-12-16 a Wednesday (row 2).
  const { container } = render(
    <Heatmap
      cells={[
        { date: "2026-12-14", state: "completed" },
        { date: "2026-12-16", state: "missed" },
      ]}
    />,
  );
  const [mon, wed] = Array.from(container.querySelectorAll("rect"));
  expect(Number(mon.getAttribute("y"))).toBeLessThan(Number(wed.getAttribute("y")));
  expect(mon.getAttribute("x")).toBe(wed.getAttribute("x"));
});
