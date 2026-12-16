import { useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import type { Category } from "../../api/types";
import { RoutineIcon } from "../../components/RoutineIcon";
import { ICON_KEYS } from "../../components/icons";
import { CATEGORY_COLORS } from "../../theme/palette";
import { useCategories } from "../routines/useRoutines";
import { useCreateCategory, useDeleteCategory, useUpdateCategory, type CategoryInput } from "./useSettings";
import styles from "./settings.module.css";

function errorText(err: unknown): string {
  if (err instanceof ApiError && err.code === "duplicate_name") return "A category with that name already exists";
  return "Couldn't save. Check your connection.";
}

function IconSelect({ value, onChange, label }: { value: string; onChange: (v: string) => void; label: string }) {
  return (
    <label className={styles.iconSelect}>
      <RoutineIcon name={value} />
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        {ICON_KEYS.map((k) => (
          <option key={k} value={k}>
            {k}
          </option>
        ))}
      </select>
    </label>
  );
}

function CategoryRow({ category }: { category: Category }) {
  const update = useUpdateCategory();
  const del = useDeleteCategory();
  const [draft, setDraft] = useState<CategoryInput>({ name: category.name, color: category.color, icon: category.icon });
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = draft.name !== category.name || draft.color !== category.color || draft.icon !== category.icon;
  const busy = update.isPending || del.isPending;

  const save = (e: FormEvent) => {
    e.preventDefault();
    const name = draft.name.trim();
    if (!name) return setError("Name can't be empty");
    setError(null);
    update.mutate({ id: category.id, ...draft, name }, { onError: (err) => setError(errorText(err)) });
  };

  return (
    <li className={styles.categoryItem}>
      <form className={styles.categoryRow} onSubmit={save}>
        <input
          type="color"
          aria-label={`Color for ${category.name}`}
          value={draft.color}
          onChange={(e) => setDraft({ ...draft, color: e.target.value.toUpperCase() })}
        />
        <IconSelect label={`Icon for ${category.name}`} value={draft.icon} onChange={(icon) => setDraft({ ...draft, icon })} />
        <input
          type="text"
          className={styles.grow}
          aria-label={`Name for ${category.name}`}
          maxLength={40}
          value={draft.name}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
        />
        <button type="submit" className={styles.secondary} disabled={busy || !dirty} aria-label={`Save ${category.name}`}>
          Save
        </button>
        {confirming ? (
          <>
            <button
              type="button"
              className={styles.danger}
              disabled={busy}
              aria-label={`Confirm delete ${category.name}`}
              onClick={() => del.mutate(category.id, { onError: (err) => setError(errorText(err)) })}
            >
              Confirm delete
            </button>
            <button type="button" className={styles.secondary} onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </>
        ) : (
          <button type="button" className={styles.secondary} disabled={busy} aria-label={`Delete ${category.name}`} onClick={() => setConfirming(true)}>
            Delete
          </button>
        )}
      </form>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
    </li>
  );
}

export function CategoriesSection() {
  const { data: categories } = useCategories();
  const create = useCreateCategory();
  const [name, setName] = useState("");
  const [color, setColor] = useState<string>(CATEGORY_COLORS[0]);
  const [icon, setIcon] = useState("circle");
  const [error, setError] = useState<string | null>(null);

  const add = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return setError("Name can't be empty");
    setError(null);
    create.mutate(
      { name: trimmed, color, icon },
      { onSuccess: () => setName(""), onError: (err) => setError(errorText(err)) },
    );
  };

  return (
    <section className={styles.section} aria-labelledby="cat-h">
      <h2 id="cat-h">Categories</h2>
      {categories?.length === 0 && <p className={styles.muted}>No categories yet.</p>}
      <ul className={styles.list}>
        {categories?.map((c) => (
          <CategoryRow key={`${c.id}:${c.name}:${c.color}:${c.icon}`} category={c} />
        ))}
      </ul>
      <form className={styles.categoryRow} onSubmit={add}>
        <input type="color" aria-label="New category color" value={color} onChange={(e) => setColor(e.target.value.toUpperCase())} />
        <IconSelect label="New category icon" value={icon} onChange={setIcon} />
        <input
          type="text"
          className={styles.grow}
          aria-label="New category name"
          placeholder="New category"
          maxLength={40}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button type="submit" className={styles.primary} disabled={create.isPending}>
          Add category
        </button>
      </form>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
