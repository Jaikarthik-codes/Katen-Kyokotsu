import { useState } from "react";
import { Link } from "react-router-dom";
import type { Routine, RoutineStatus } from "../../api/types";
import { RoutineIcon } from "../../components/RoutineIcon";
import { ReorderList } from "./ReorderList";
import { RoutineActions } from "./RoutineActions";
import styles from "./routines.module.css";
import { useReorder, useRoutines } from "./useRoutines";

const TABS: { status: RoutineStatus; label: string }[] = [
  { status: "active", label: "Active" },
  { status: "paused", label: "Paused" },
  { status: "archived", label: "Archived" },
];

export function RoutinesPage() {
  const [status, setStatus] = useState<RoutineStatus>("active");
  const routines = useRoutines(status);
  const reorder = useReorder();

  const body = () => {
    if (routines.isPending) return <p className={styles.note}>Loading…</p>;
    if (routines.isError) {
      return (
        <p className={styles.note}>
          Couldn't load routines.{" "}
          <button type="button" className={styles.secondary} onClick={() => void routines.refetch()}>
            Retry
          </button>
        </p>
      );
    }
    if (routines.data.length === 0) return <p className={styles.note}>No {status} routines.</p>;
    if (status === "active") {
      return (
        <ReorderList
          routines={routines.data}
          onReorder={(ids) => reorder.mutate(ids)}
          renderActions={(r) => <RoutineActions routine={r} />}
        />
      );
    }
    return (
      <ul className={styles.list}>
        {routines.data.map((r: Routine) => (
          <li key={r.id} className={styles.row_item}>
            <div className={styles.rowMain}>
              <RoutineIcon name={r.icon} />
              <Link to={`/routines/${r.id}`} className={styles.rowName}>
                {r.name}
              </Link>
            </div>
            <RoutineActions routine={r} />
          </li>
        ))}
      </ul>
    );
  };

  return (
    <main className="page">
      <div className={styles.header}>
        <h1>Routines</h1>
        <Link to="/routines/new" className={styles.primary}>
          New routine
        </Link>
      </div>
      <div role="tablist" className={styles.tabs}>
        {TABS.map((t) => (
          <button
            key={t.status}
            type="button"
            role="tab"
            aria-selected={status === t.status}
            className={styles.tab}
            onClick={() => setStatus(t.status)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel">{body()}</div>
    </main>
  );
}
