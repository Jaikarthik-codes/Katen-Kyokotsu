import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../components/Toast";
import { iosNeedsHomeScreen, isPushSubscribed, pushSupported, subscribeToPush, unsubscribeFromPush } from "../../pwa/push";
import { useSendTestPush, useSettings, useUpdateSettings, type SettingsPatch } from "./useSettings";
import styles from "./settings.module.css";

// The backend's default summary time.
const DEFAULT_SUMMARY_TIME = "21:30";
const IOS_PUSH_HELP =
  "On iPhone, add this app to your Home Screen first (Share → Add to Home Screen), then open it from there to turn on notifications.";
const pushStatusKey = ["push", "subscribed"] as const;

/** Edits a local draft and saves it once, when the field is left or Enter is pressed. */
function SummaryTimeInput({
  saved,
  saving,
  onSave,
}: {
  saved: string;
  saving: boolean;
  onSave: (time: string, done: () => void) => void;
}) {
  // null when not editing: the field then shows the saved time (also after a save or a failed one).
  const [draft, setDraft] = useState<string | null>(null);
  const sending = useRef(false);
  const commit = () => {
    if (draft === null || sending.current) return;
    if (!draft || draft === saved) {
      setDraft(null);
      return;
    }
    sending.current = true;
    onSave(draft, () => {
      sending.current = false;
      setDraft(null);
    });
  };
  return (
    <input
      type="time"
      aria-label="Daily summary time"
      value={draft ?? saved}
      // Read-only rather than disabled while saving, so keyboard focus stays in the field.
      readOnly={saving}
      aria-busy={saving || undefined}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === "Enter") commit();
      }}
    />
  );
}

export function NotificationsSection() {
  const { data: settings } = useSettings();
  const update = useUpdateSettings();
  const test = useSendTestPush();
  const toast = useToast();
  const qc = useQueryClient();
  const canPush = pushSupported();
  const subscribed = useQuery({ queryKey: pushStatusKey, queryFn: isPushSubscribed, enabled: canPush });
  const [busy, setBusy] = useState(false);
  const [deviceMsg, setDeviceMsg] = useState<string | null>(null);
  if (!settings) return null;

  // Settled on the call's own promise: callbacks passed to mutate() only run for the latest call on
  // this hook, which the checkboxes share, so a quick tap could drop the time field's callback.
  const save = (patch: SettingsPatch, settled?: () => void) =>
    void update
      .mutateAsync(patch)
      .catch(() => toast.show("Couldn't save. Check your connection."))
      .finally(settled);

  // Success shows in the subscription status line; only problems need a message.
  const changeDevice = async (change: () => Promise<string | null>, failure: string) => {
    setBusy(true);
    setDeviceMsg(null);
    try {
      setDeviceMsg(await change());
    } catch {
      setDeviceMsg(failure);
    } finally {
      setBusy(false);
      void qc.invalidateQueries({ queryKey: pushStatusKey });
    }
  };

  const enableHere = () =>
    changeDevice(async () => {
      const result = await subscribeToPush();
      if (result === "denied") return "Notifications are blocked. Allow them in your browser settings.";
      if (result === "unsupported") return "This browser can't receive notifications.";
      return null;
    }, "Couldn't turn on notifications. Try again.");

  const disableHere = () =>
    changeDevice(async () => {
      await unsubscribeFromPush();
      return null;
    }, "Couldn't turn off notifications. Try again.");

  const sendTest = () =>
    test.mutate(undefined, {
      onSuccess: (r) =>
        toast.show(r.sent > 0 ? "Test sent" : "No device received it. Enable notifications on this device first."),
      onError: () => toast.show("Couldn't send the test."),
    });

  const savedTime = settings.daily_summary_time?.slice(0, 5);

  return (
    <section className={styles.section} aria-labelledby="notif-h">
      <h2 id="notif-h">Notifications</h2>
      {canPush ? (
        <>
          {subscribed.data !== undefined && (
            <p className={styles.muted} role="status">
              {subscribed.data ? "Notifications are on for this device." : "Notifications are off for this device."}
            </p>
          )}
          <div className={styles.row}>
            <button type="button" className={styles.secondary} disabled={busy} onClick={enableHere}>
              Enable on this device
            </button>
            <button type="button" className={styles.secondary} disabled={busy} onClick={disableHere}>
              Disable on this device
            </button>
          </div>
        </>
      ) : (
        <p className={styles.muted}>
          {iosNeedsHomeScreen() ? IOS_PUSH_HELP : "This browser doesn't support push notifications."}
        </p>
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
            checked={savedTime !== undefined}
            disabled={update.isPending}
            onChange={(e) => save({ daily_summary_time: e.target.checked ? DEFAULT_SUMMARY_TIME : null })}
          />
          Daily summary
        </label>
        {savedTime !== undefined && (
          <SummaryTimeInput
            saved={savedTime}
            saving={update.isPending}
            onSave={(time, done) => save({ daily_summary_time: time }, done)}
          />
        )}
      </div>
      <button type="button" className={styles.secondary} disabled={test.isPending} onClick={sendTest}>
        Send test
      </button>
    </section>
  );
}
