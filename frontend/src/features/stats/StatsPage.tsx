import { useState } from "react";
import { Link } from "react-router-dom";
import type { DayStat, HeatState } from "../../api/types";
import { Heatmap } from "../../components/Heatmap";
import { addDays, isoRange } from "../../lib/dates";
import { BadgeGrid } from "../gamification/BadgeGrid";
import { LevelCard } from "../gamification/LevelCard";
import { useGamification } from "../gamification/useGamification";
import { useRoutines, useRoutineStats } from "../routines/useRoutines";
import { useToday } from "../today/useToday";
import { CompletionChart } from "./CompletionChart";
import styles from "./stats.module.css";
import { useHeatmap, useOverview } from "./useStats";

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function stateOf(s: DayStat | undefined): HeatState {
  if (!s || s.due === 0) return "not_due";
  if (s.percent >= 100) return "completed";
  if (s.percent > 0) return "partial";
  return "missed";
}

function RoutineStreak({ id, name }: { id: string; name: string }) {
  const { data } = useRoutineStats(id);
  return (
    <li>
      <Link to={`/routines/${id}`}>
        <span>{name}</span>
        <span className={styles.muted}>{data ? `${data.current_streak} day streak` : "…"}</span>
      </Link>
    </li>
  );
}

export function StatsPage() {
  const [period, setPeriod] = useState<"week" | "month">("week");
  const overview = useOverview(period);
  const today = useToday().data?.date;
  const from = today ? addDays(today, -364) : undefined;
  const heat = useHeatmap(from, today);
  const routines = useRoutines("active");
  const gam = useGamification();

  const byDate = new Map((heat.data ?? []).map((d) => [d.date, d]));
  const cells = from && today ? isoRange(from, today).map((date) => ({ date, state: stateOf(byDate.get(date)) })) : [];
  const o = overview.data;

  return (
    <main className={styles.page}>
      <h1>Stats</h1>
      <div className={styles.toggle}>
        {(["week", "month"] as const).map((p) => (
          <button key={p} type="button" aria-pressed={period === p} onClick={() => setPeriod(p)}>
            {p === "week" ? "Week" : "Month"}
          </button>
        ))}
      </div>
      {o && (
        <section className={styles.card} aria-label="Totals">
          <div className={styles.big}>{o.totals.percent}%</div>
          <p className={styles.muted}>
            <span>{`${o.totals.completed} of ${o.totals.due}`}</span> completed
          </p>
          <CompletionChart days={o.days} />
          {o.best_weekday !== null && <p>Best day: {WEEKDAYS[o.best_weekday]}</p>}
          {o.worst_weekday !== null && <p>Hardest day: {WEEKDAYS[o.worst_weekday]}</p>}
        </section>
      )}
      {cells.length > 0 && (
        <section className={styles.card}>
          <h2 className={styles.cardTitle}>Last 365 days</h2>
          <Heatmap cells={cells} />
        </section>
      )}
      <section className={styles.card}>
        <h2 className={styles.cardTitle}>Routines</h2>
        <ul className={styles.list}>
          {(routines.data ?? []).map((r) => (
            <RoutineStreak key={r.id} id={r.id} name={r.name} />
          ))}
        </ul>
      </section>
      <section>
        <h2>Achievements</h2>
        <LevelCard />
        <BadgeGrid badges={gam.data?.badges ?? []} />
      </section>
    </main>
  );
}
