import { Link, useNavigate, useParams } from "react-router-dom";
import { Heatmap } from "../../components/Heatmap";
import { RoutineIcon } from "../../components/RoutineIcon";
import { RoutineActions } from "./RoutineActions";
import styles from "./routines.module.css";
import { useRoutine, useRoutineStats } from "./useRoutines";

export function RoutineDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const routine = useRoutine(id);
  const stats = useRoutineStats(id);

  if (routine.isPending) return <main className="page">Loading…</main>;
  if (routine.isError) {
    return (
      <main className="page">
        <p>Couldn't load this routine.</p>
        <Link to="/routines">Back to routines</Link>
      </main>
    );
  }
  const r = routine.data;
  const s = stats.data;
  return (
    <main className="page">
      <Link to="/routines">Routines</Link>
      <h1 className={styles.title}>
        <RoutineIcon name={r.icon} size={24} /> {r.name}
      </h1>
      {r.description && <p className={styles.note}>{r.description}</p>}
      {stats.isError && <p className={styles.note}>Couldn't load stats.</p>}
      {s && (
        <>
          <dl className={styles.stats}>
            <div>
              <dt>Current streak</dt>
              <dd>{s.current_streak}</dd>
            </div>
            <div>
              <dt>Best streak</dt>
              <dd>{s.best_streak}</dd>
            </div>
            <div>
              <dt>Last 30 days</dt>
              <dd>{Math.round(s.completion_rate_30d * 100)}%</dd>
            </div>
            <div>
              <dt>Total completions</dt>
              <dd>{s.total_completions}</dd>
            </div>
          </dl>
          <Heatmap cells={s.heatmap} />
        </>
      )}
      <RoutineActions routine={r} onDeleted={() => navigate("/routines")} />
    </main>
  );
}
