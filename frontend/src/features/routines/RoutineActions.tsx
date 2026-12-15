import { useState } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../../api/client";
import type { Routine } from "../../api/types";
import styles from "./routines.module.css";
import { useRoutineAction } from "./useRoutines";
import type { RoutineAction } from "./useRoutines";

export const HAS_HISTORY = "This routine has history — archive it instead.";

/** Row actions shared by the list and the detail page. */
export function RoutineActions({ routine, onDeleted }: { routine: Routine; onDeleted?: () => void }) {
  const act = useRoutineAction();
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { id, name, status } = routine;

  const run = (action: RoutineAction) => {
    setError(null);
    act.mutate(
      { id, action },
      {
        onSuccess: () => {
          setConfirming(false);
          if (action === "delete") onDeleted?.();
        },
        onError: (err) => {
          setConfirming(false);
          setError(
            err instanceof ApiError && err.code === "has_entries"
              ? HAS_HISTORY
              : "Couldn't update the routine. Try again.",
          );
        },
      },
    );
  };

  const busy = act.isPending;
  return (
    <div className={styles.actions}>
      <Link to={`/routines/${id}/edit`} className={styles.secondary} aria-label={`Edit ${name}`}>
        Edit
      </Link>
      {status === "active" && (
        <button type="button" className={styles.secondary} disabled={busy} aria-label={`Pause ${name}`} onClick={() => run("pause")}>
          Pause
        </button>
      )}
      {status === "paused" && (
        <button type="button" className={styles.secondary} disabled={busy} aria-label={`Resume ${name}`} onClick={() => run("resume")}>
          Resume
        </button>
      )}
      {status !== "archived" ? (
        <button type="button" className={styles.secondary} disabled={busy} aria-label={`Archive ${name}`} onClick={() => run("archive")}>
          Archive
        </button>
      ) : (
        <button type="button" className={styles.secondary} disabled={busy} aria-label={`Unarchive ${name}`} onClick={() => run("unarchive")}>
          Unarchive
        </button>
      )}
      {confirming ? (
        <>
          <button type="button" className={styles.danger} disabled={busy} aria-label={`Confirm delete ${name}`} onClick={() => run("delete")}>
            Confirm delete
          </button>
          <button type="button" className={styles.secondary} onClick={() => setConfirming(false)}>
            Cancel
          </button>
        </>
      ) : (
        <button type="button" className={styles.secondary} aria-label={`Delete ${name}`} onClick={() => setConfirming(true)}>
          Delete
        </button>
      )}
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
