import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import { aiErrorMessage } from "../../api/aiErrors";
import type { RoutineDraft, RoutineInput } from "../../api/types";
import { useToast } from "../../components/Toast";
import { RoutineForm } from "./RoutineForm";
import styles from "./routines.module.css";
import { useCategories, useQuickAdd, useRoutine, useSaveRoutine } from "./useRoutines";

const FIELD_KEYS = new Set([
  "name", "description", "type", "target_count", "unit", "target_minutes", "target_time",
  "time_of_day", "schedule_type", "weekdays", "times_per_week", "category_id", "icon",
  "reminder_time", "start_date",
]);

function fieldErrorsFrom(err: unknown): Record<string, string> {
  const out: Record<string, string> = {};
  if (err instanceof ApiError && Array.isArray(err.details)) {
    for (const d of err.details as { loc?: unknown[]; msg?: string }[]) {
      const key = (d.loc ?? []).find((p): p is string => typeof p === "string" && FIELD_KEYS.has(p));
      if (key && d.msg && !out[key]) out[key] = d.msg;
    }
  }
  return out;
}

function saveMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "type_locked") return "This routine has history, so its type can't change.";
    if (err.code === "network") return err.message;
    if (err.code === "validation_error") return "Please fix the highlighted fields.";
  }
  return "Couldn't save the routine.";
}

export function RoutineEditorPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const existing = useRoutine(id);
  const categories = useCategories();
  const save = useSaveRoutine();
  const quickAdd = useQuickAdd();
  const [text, setText] = useState("");
  const [draft, setDraft] = useState<{ n: number; value: Partial<RoutineInput> } | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const fillWithAi = (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    setAiError(null);
    quickAdd.mutate(text.trim(), {
      onSuccess: (d: RoutineDraft) => {
        const { category_name, why, ...rest } = d;
        void why;
        const match = category_name
          ? categories.data?.find((c) => c.name.toLowerCase() === category_name.toLowerCase())
          : undefined;
        setDraft((cur) => ({ n: (cur?.n ?? 0) + 1, value: { ...rest, category_id: match?.id ?? null } }));
      },
      onError: (err) => setAiError(aiErrorMessage(err)),
    });
  };

  const onSubmit = (body: RoutineInput) => {
    setFormError(null);
    setFieldErrors({});
    save.mutate(
      { id, body },
      {
        onSuccess: (r) => {
          toast.show("Saved");
          navigate(id ? `/routines/${id}` : `/routines/${r.id}`);
        },
        onError: (err) => {
          setFieldErrors(fieldErrorsFrom(err));
          setFormError(saveMessage(err));
        },
      },
    );
  };

  if (id && existing.isPending) {
    return <main>Loading…</main>;
  }
  if (id && existing.isError) {
    return (
      <main>
        <p>Couldn't load this routine.</p>
        <Link to="/routines" className={styles.link}>
          Back to routines
        </Link>
      </main>
    );
  }

  const initial = draft?.value ?? existing.data;
  return (
    <main>
      <h1>{id ? "Edit routine" : "New routine"}</h1>
      {!id && (
        <form className={styles.quickAdd} onSubmit={fillWithAi}>
          <label className={styles.field}>
            <span>Describe it</span>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Drink 8 glasses of water daily" />
          </label>
          <button type="submit" className={styles.secondary} disabled={quickAdd.isPending || !text.trim()}>
            Fill with AI
          </button>
          {aiError && (
            <p className={styles.error} role="alert">
              {aiError}
            </p>
          )}
        </form>
      )}
      {formError && (
        <p className={styles.error} role="alert">
          {formError}
        </p>
      )}
      <RoutineForm
        key={draft?.n ?? 0}
        initial={initial}
        onSubmit={onSubmit}
        submitting={save.isPending}
        serverErrors={fieldErrors}
      />
      <Link to={id ? `/routines/${id}` : "/routines"} className={styles.link}>
        Cancel
      </Link>
    </main>
  );
}
