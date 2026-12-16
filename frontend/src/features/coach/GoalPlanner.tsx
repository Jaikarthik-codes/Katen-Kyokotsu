import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { aiErrorMessage } from "../../api/aiErrors";
import type { RoutineDraft } from "../../api/types";
import { useCategories, useSaveRoutine } from "../routines/useRoutines";
import { usePlan } from "./useAI";
import styles from "./coach.module.css";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function scheduleSummary(d: RoutineDraft): string {
  if (d.schedule_type === "weekdays") return (d.weekdays ?? []).map((w) => DAYS[w]).join(", ");
  if (d.schedule_type === "times_per_week") return `${d.times_per_week ?? 1}× per week`;
  return "Daily";
}

export function GoalPlanner() {
  const [goal, setGoal] = useState("");
  const [drafts, setDrafts] = useState<RoutineDraft[]>([]);
  const [selected, setSelected] = useState<boolean[]>([]);
  const [added, setAdded] = useState<number | null>(null);
  const [addError, setAddError] = useState<string | null>(null);
  const plan = usePlan();
  const categories = useCategories();
  const save = useSaveRoutine();

  function submit(e: FormEvent) {
    e.preventDefault();
    const text = goal.trim();
    if (!text || plan.isPending) return;
    setAdded(null);
    setAddError(null);
    plan.mutate(text, {
      onSuccess: (res) => {
        setDrafts(res.drafts);
        setSelected(res.drafts.map(() => true));
      },
    });
  }

  async function addSelected() {
    if (save.isPending) return;
    setAddError(null);
    const cats = categories.data ?? (await categories.refetch()).data ?? [];
    let count = 0;
    const remaining: RoutineDraft[] = [];
    const remainingSel: boolean[] = [];
    for (let i = 0; i < drafts.length; i++) {
      const { category_name, why: _why, ...body } = drafts[i];
      void _why;
      if (!selected[i]) {
        remaining.push(drafts[i]);
        remainingSel.push(false);
        continue;
      }
      const cat = cats.find((c) => c.name.toLowerCase() === (category_name ?? "").toLowerCase());
      try {
        await save.mutateAsync({ body: { ...body, category_id: cat?.id ?? null } });
        count++;
      } catch {
        setAddError("Couldn't add some routines. Try again.");
        remaining.push(drafts[i]);
        remainingSel.push(true);
      }
    }
    setAdded(count);
    setDrafts(remaining);
    setSelected(remainingSel);
  }

  return (
    <section className={styles.section} aria-labelledby="planner-h">
      <h2 id="planner-h" className={styles.heading}>
        Goal planner
      </h2>
      <form onSubmit={submit} className={styles.form}>
        <label className={styles.label}>
          Goal
          <input
            className={styles.input}
            value={goal}
            maxLength={300}
            placeholder="e.g. Get fit for a 10k"
            onChange={(e) => setGoal(e.target.value)}
          />
        </label>
        <button type="submit" className={styles.button} disabled={plan.isPending || goal.trim() === ""}>
          {plan.isPending ? "Planning…" : "Plan"}
        </button>
      </form>
      {plan.isError && (
        <p role="alert" className={styles.error}>
          {aiErrorMessage(plan.error)}
        </p>
      )}
      {drafts.length > 0 && (
        <>
          <ul className={styles.drafts}>
            {drafts.map((d, i) => (
              <li key={i} className={styles.card}>
                <label className={styles.draft}>
                  <input
                    type="checkbox"
                    className={styles.check}
                    checked={selected[i] ?? false}
                    onChange={(e) => setSelected((s) => s.map((v, j) => (j === i ? e.target.checked : v)))}
                    aria-label={d.name}
                  />
                  <span>
                    <strong>{d.name}</strong>
                    <span className={styles.muted}> · {scheduleSummary(d)}</span>
                    {d.why && <span className={styles.why}>{d.why}</span>}
                  </span>
                </label>
              </li>
            ))}
          </ul>
          <button
            type="button"
            className={styles.button}
            disabled={save.isPending || !selected.some(Boolean)}
            onClick={() => void addSelected()}
          >
            {save.isPending ? "Adding…" : "Add selected"}
          </button>
        </>
      )}
      {addError && (
        <p role="alert" className={styles.error}>
          {addError}
        </p>
      )}
      {added !== null && added > 0 && (
        <p role="status">
          <span>
            Added {added} {added === 1 ? "routine" : "routines"}
          </span>{" "}
          <Link to="/" className={styles.link}>
            Go to Today
          </Link>
        </p>
      )}
    </section>
  );
}
