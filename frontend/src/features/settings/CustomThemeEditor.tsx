import { useEffect, useState } from "react";
import { useToast } from "../../components/Toast";
import { applyTheme } from "../../theme/applyTheme";
import { themeTokensFor, type ThemeTokens } from "../../theme/themes";
import { tokensToCustomTheme, useSettings, useUpdateSettings } from "./useSettings";
import styles from "./settings.module.css";

export const FONTS = ["Space Grotesk", "Inter", "Poppins", "Nunito", "DM Sans", "Sora", "Zen Maru Gothic"];

const COLOR_FIELDS: { key: Exclude<keyof ThemeTokens, "font" | "radius">; label: string }[] = [
  { key: "bg", label: "Background" },
  { key: "card", label: "Card" },
  { key: "text", label: "Text" },
  { key: "muted", label: "Muted text" },
  { key: "accent", label: "Accent" },
  { key: "accentInk", label: "Text on accent" },
  { key: "done", label: "Done" },
  { key: "warm", label: "Warm" },
];

export function CustomThemeEditor({ onSaved, onCancel }: { onSaved: () => void; onCancel: () => void }) {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const toast = useToast();
  // Start from the saved theme (custom if already custom, else the preset in use).
  const [draft, setDraft] = useState<ThemeTokens>(() => themeTokensFor(settings));

  // Live preview on the whole app; ThemeSection restores the saved theme on cancel or leave.
  useEffect(() => {
    applyTheme(draft);
  }, [draft]);

  const set = <K extends keyof ThemeTokens>(key: K, value: ThemeTokens[K]) => setDraft((d) => ({ ...d, [key]: value }));

  const save = () =>
    update.mutate(
      { theme: "custom", custom_theme: tokensToCustomTheme(draft) },
      {
        onSuccess: () => {
          toast.show("Theme saved");
          onSaved();
        },
        onError: () => toast.show("Couldn't save. Check your connection."),
      },
    );

  return (
    <div className={styles.editor}>
      <div className={styles.colorGrid}>
        {COLOR_FIELDS.map(({ key, label }) => (
          <label key={key} className={styles.colorField}>
            <input type="color" value={draft[key]} onChange={(e) => set(key, e.target.value.toUpperCase())} />
            {label}
          </label>
        ))}
      </div>
      <label className={styles.field}>
        Font
        <select value={draft.font} onChange={(e) => set("font", e.target.value)}>
          {FONTS.map((f) => (
            <option key={f} value={f}>
              {f}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        Corner radius <span className={styles.muted}>{draft.radius}px</span>
        <input type="range" aria-label="Corner radius" min={0} max={28} step={1} value={draft.radius} onChange={(e) => set("radius", Number(e.target.value))} />
      </label>
      <div className={styles.preview} aria-label="Theme preview">
        <p className={styles.previewTitle}>Preview</p>
        <div className={styles.previewCard}>
          <span>Morning run</span>
          <span className={styles.previewDone}>Done</span>
        </div>
        <button type="button" className={styles.previewButton} tabIndex={-1}>
          Accent button
        </button>
      </div>
      <div className={styles.row}>
        <button type="button" className={styles.primary} disabled={update.isPending} onClick={save}>
          Save custom theme
        </button>
        <button type="button" className={styles.secondary} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}
