import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { DayStat } from "../../api/types";

function cssVar(name: string): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || "currentColor";
}

export function CompletionChart({ days }: { days: DayStat[] }) {
  const data = days.map((d) => ({ label: d.date.slice(5), percent: d.percent }));
  const muted = cssVar("--muted");
  return (
    <div role="img" aria-label="Daily completion percent" style={{ width: "100%", height: 160 }}>
      <ResponsiveContainer width="100%" height="100%" initialDimension={{ width: 320, height: 160 }}>
        <BarChart data={data}>
          <XAxis dataKey="label" stroke={muted} tick={{ fill: muted, fontSize: 11 }} />
          <YAxis domain={[0, 100]} width={32} stroke={muted} tick={{ fill: muted, fontSize: 11 }} />
          <Tooltip
            formatter={(v) => `${v}%`}
            contentStyle={{ background: cssVar("--card"), border: `1px solid ${muted}`, color: cssVar("--text") }}
          />
          <Bar dataKey="percent" fill={cssVar("--done")} radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
