import { useState } from "react";
import { useToast } from "../../components/Toast";
import { pushSupported, subscribeToPush, unsubscribeFromPush } from "../../pwa/push";
import { useSendTestPush, useSettings, useUpdateSettings, type SettingsPatch } from "./useSettings";
import styles from "./settings.module.css";

const DEFAULT_SUMMARY_TIME = "20:00";

export function NotificationsSection() {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const test = useSendTestPush();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [deviceMsg, setDeviceMsg] = useState<string | null>(null);
  if (!settings) return null;

  const save = (patch: SettingsPatch) =>
    update.mutate(patch, { onError: () => toast.show("Couldn't save. Check your connection.") });

  const enableHere = async () => {
    setBusy(true);
    try {
      const result = await subscribeToPush();
      setDeviceMsg(
        result === "subscribed"
          ? "Notifications are on for this device."
          : result === "denied"
            ? "Notifications are blocked. Allow them in your browser settings."
            : "This browser can't receive notifications.",
      );
    } catch {
      setDeviceMsg("Couldn't turn on notifications. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const disableHere = async () => {
    setBusy(true);
    try {
      await unsubscribeFromPush();
      setDeviceMsg("Notifications are off for this device.");
    } catch {
      setDeviceMsg("Couldn't turn off notifications. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const sendTest = () =>
    test.mutate(undefined, {
      onSuccess: (r) =>
        toast.show(r.sent > 0 ? "Test sent" : "No device received it. Enable notifications on this device first."),
      onError: () => toast.show("Couldn't send the test."),
    });

  const summaryOn = settings.daily_summary_time !== null;

  return (
    <section className={styles.section} aria-labelledby="notif-h">
      <h2 id="notif-h">Notifications</h2>
      {pushSupported() ? (
        <div className={styles.row}>
          <button type="button" className={styles.secondary} disabled={busy} onClick={enableHere}>
            Enable on this device
          </button>
          <button type="button" className={styles.secondary} disabled={busy} onClick={disableHere}>
            Disable on this device
          </button>
        </div>
      ) : (
        <p className={styles.muted}>This browser doesn't support push notifications.</p>
      )}
      {deviceMsg && (
        <p className={styles.muted} role="status">
          {deviceMsg}
        </p>
      )}
      <label className={styles.check}>
        <input
          type="checkbox"
          checked={settings.reminders_enabled}
          disabled={update.isPending}
          onChange={(e) => save({ reminders_enabled: e.target.checked })}
        />
        Routine reminders
      </label>
      <div className={styles.row}>
        <label className={styles.check}>
          <input
            type="checkbox"
            checked={summaryOn}
            disabled={update.isPending}
            onChange={(e) => save({ daily_summary_time: e.target.checked ? DEFAULT_SUMMARY_TIME : null })}
          />
          Daily summary
        </label>
        {summaryOn && (
          <input
            type="time"
            aria-label="Daily summary time"
            value={settings.daily_summary_time?.slice(0, 5) ?? DEFAULT_SUMMARY_TIME}
            onChange={(e) => e.target.value && save({ daily_summary_time: e.target.value })}
          />
        )}
      </div>
      <button type="button" className={styles.secondary} disabled={test.isPending} onClick={sendTest}>
        Send test
      </button>
    </section>
  );
}
