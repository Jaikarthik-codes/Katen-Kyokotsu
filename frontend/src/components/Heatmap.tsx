import type { HeatState } from "../api/types";
import { weekdayOf } from "../lib/dates";

const SIZE = 12;
const GAP = 3;
const STEP = SIZE + GAP;

const PARTIAL = "color-mix(in srgb, var(--done) 45%, var(--card))";

function cellStyle(state: HeatState): { fill: string; stroke?: string } {
  switch (state) {
    case "completed":
      return { fill: "var(--done)" };
    case "late":
    case "partial":
      return { fill: PARTIAL };
    case "missed":
      return { fill: "var(--track)" };
    case "skipped":
      return { fill: "none", stroke: "var(--muted)" };
    default:
      return { fill: "transparent" };
  }
}

export function Heatmap({ cells }: { cells: { date: string; state: HeatState }[] }) {
  const first = cells.length ? weekdayOf(cells[0].date) : 0;
  const weeks = Math.ceil((cells.length + first) / 7) || 1;
  const completed = cells.filter((c) => c.state === "completed" || c.state === "late").length;
  const label = `Last ${cells.length} days: ${completed} completed`;

  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${weeks * STEP} ${7 * STEP}`}
      width="100%"
      style={{ maxWidth: weeks * STEP, display: "block" }}
    >
      {cells.map((c, i) => {
        const idx = i + first;
        const s = cellStyle(c.state);
        return (
          <rect
            key={c.date}
            x={Math.floor(idx / 7) * STEP}
            y={(idx % 7) * STEP}
            width={SIZE}
            height={SIZE}
            rx={2}
            style={{ fill: s.fill, stroke: s.stroke, strokeWidth: s.stroke ? 1 : 0 }}
          >
            <title>{`${c.date}: ${c.state}`}</title>
          </rect>
        );
      })}
    </svg>
  );
}
