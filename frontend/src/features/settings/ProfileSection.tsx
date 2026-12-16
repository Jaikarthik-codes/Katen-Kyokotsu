import { useState, type FormEvent } from "react";
import { useToast } from "../../components/Toast";
import { useSettings, useUpdateSettings, type SettingsPatch } from "./useSettings";
import styles from "./settings.module.css";

const WEEK_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function timeZones(current: string): string[] {
  const zones = typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : [];
  return zones.includes(current) ? zones : [current, ...zones];
}

export function ProfileSection() {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const toast = useToast();
  const [name, setName] = useState<string | null>(null);
  if (!settings) return null;

  const save = (patch: SettingsPatch, done?: () => void) =>
    update.mutate(patch, {
      onSuccess: () => done?.(),
      onError: () => toast.show("Couldn't save. Check your connection."),
    });

  const shownName = name ?? settings.display_name;
  const submitName = (e: FormEvent) => {
    e.preventDefault();
    save({ display_name: shownName.trim() }, () => setName(null));
  };

  return (
    <section className={styles.section} aria-labelledby="profile-h">
      <h2 id="profile-h">Profile</h2>
      <form className={styles.row} onSubmit={submitName}>
        <label className={styles.field}>
          Display name
          <input
            type="text"
            maxLength={40}
            value={shownName}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <button type="submit" className={styles.secondary} disabled={update.isPending || shownName === settings.display_name}>
          Save name
        </button>
      </form>
      <label className={styles.field}>
        Timezone
        <select value={settings.timezone} disabled={update.isPending} onChange={(e) => save({ timezone: e.target.value })}>
          {timeZones(settings.timezone).map((z) => (
            <option key={z} value={z}>
              {z}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        Week starts on
        <select value={settings.week_start} disabled={update.isPending} onChange={(e) => save({ week_start: Number(e.target.value) })}>
          {WEEK_DAYS.map((d, i) => (
            <option key={d} value={i}>
              {d}
            </option>
          ))}
        </select>
      </label>
    </section>
  );
}
