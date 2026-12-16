import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../components/Toast";
import { applyTheme } from "../../theme/applyTheme";
import { THEMES, themeTokensFor } from "../../theme/themes";
import type { Settings, ThemeKey } from "../../api/types";
import { CustomThemeEditor } from "./CustomThemeEditor";
import { settingsKey, useSettings, useUpdateSettings } from "./useSettings";
import styles from "./settings.module.css";

const KEYS = Object.keys(THEMES) as Exclude<ThemeKey, "custom">[];

export function ThemeSection() {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const toast = useToast();
  const [editingCustom, setEditingCustom] = useState(false);
  const qc = useQueryClient();
  const editingRef = useRef(false);
  useEffect(() => {
    editingRef.current = editingCustom;
  }, [editingCustom]);

  const restoreSaved = () => applyTheme(themeTokensFor(qc.getQueryData<Settings>(settingsKey)));
  // Leaving the page mid-edit drops the unsaved preview.
  useEffect(
    () => () => {
      if (editingRef.current) applyTheme(themeTokensFor(qc.getQueryData<Settings>(settingsKey)));
    },
    [qc],
  );
  if (!settings) return null;

  const active = editingCustom ? "custom" : settings.theme;
  const customSaved = settings.theme === "custom" && !editingCustom;

  const choose = (key: Exclude<ThemeKey, "custom">) => {
    setEditingCustom(false);
    applyTheme(THEMES[key]);
    update.mutate(
      { theme: key },
      {
        onError: () => {
          applyTheme(themeTokensFor(settings));
          toast.show("Couldn't save. Check your connection.");
        },
      },
    );
  };

  return (
    <section className={styles.section} aria-labelledby="theme-h">
      <h2 id="theme-h">Theme</h2>
      <div className={styles.swatches} role="radiogroup" aria-label="Theme">
        {KEYS.map((key) => {
          const t = THEMES[key];
          return (
            <label key={key} className={styles.swatch}>
              <input
                type="radio"
                name="theme"
                className={styles.radio}
                checked={active === key}
                onChange={() => choose(key)}
                aria-label={t.label}
              />
              <span className={styles.swatchFace} style={{ background: t.bg, color: t.text, borderRadius: t.radius }}>
                <span className={styles.swatchDots}>
                  <i style={{ background: t.accent }} />
                  <i style={{ background: t.done }} />
                  <i style={{ background: t.card }} />
                </span>
                <span className={styles.swatchLabel}>{t.label}</span>
              </span>
            </label>
          );
        })}
        <label className={styles.swatch}>
          <input
            type="radio"
            name="theme"
            className={styles.radio}
            checked={active === "custom"}
            onChange={() => setEditingCustom(true)}
            aria-label="Custom"
          />
          <span className={`${styles.swatchFace} ${styles.customFace}`}>
            <span className={styles.swatchLabel}>Custom</span>
          </span>
        </label>
      </div>
      {customSaved && (
        <button type="button" className={styles.secondary} onClick={() => setEditingCustom(true)}>
          Edit custom theme
        </button>
      )}
      {editingCustom && (
        <CustomThemeEditor
          onSaved={() => setEditingCustom(false)}
          onCancel={() => {
            setEditingCustom(false);
            restoreSaved();
          }}
        />
      )}
    </section>
  );
}
