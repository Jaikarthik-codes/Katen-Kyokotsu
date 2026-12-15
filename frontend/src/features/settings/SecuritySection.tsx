import { useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import { useToast } from "../../components/Toast";
import { useLock } from "../auth/useAuth";
import { useChangePin, useDevices, useRevokeAll } from "./useSettings";
import styles from "./settings.module.css";

function pinError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.code === "wrong_pin") return "Current PIN is wrong";
    if (err.code === "too_many_attempts") return "Too many attempts. Try again later.";
    if (err.status === 422) return "PIN must be 6 to 64 characters";
  }
  return "Couldn't change the PIN. Check your connection.";
}

function formatSeen(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString();
}

function ChangePin() {
  const change = useChangePin();
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (next.length < 6 || next.length > 64) return setError("PIN must be 6 to 64 characters");
    if (next !== confirm) return setError("New PINs don't match");
    setError(null);
    change.mutate(
      { current_pin: current, new_pin: next },
      {
        onSuccess: () => {
          setCurrent("");
          setNext("");
          setConfirm("");
          toast.show("PIN changed");
        },
        onError: (err) => setError(pinError(err)),
      },
    );
  };

  return (
    <form className={styles.form} onSubmit={submit}>
      <h3>Change PIN</h3>
      <label className={styles.field}>
        Current PIN
        <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
      </label>
      <label className={styles.field}>
        New PIN
        <input type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
      </label>
      <label className={styles.field}>
        Confirm new PIN
        <input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      </label>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      <button type="submit" className={styles.primary} disabled={change.isPending || !current || !next}>
        Change PIN
      </button>
    </form>
  );
}

export function SecuritySection() {
  const { data: devices } = useDevices();
  const lock = useLock();
  const revoke = useRevokeAll();
  const toast = useToast();
  const [confirming, setConfirming] = useState(false);

  return (
    <section className={styles.section} aria-labelledby="sec-h">
      <h2 id="sec-h">Security</h2>
      <ChangePin />
      <h3>Devices</h3>
      <ul className={styles.list}>
        {devices?.map((d) => (
          <li key={d.id} className={styles.device}>
            <span>{d.label}</span>
            {d.current && <span className={styles.badge}>This device</span>}
            <span className={styles.muted}>Last seen {formatSeen(d.last_seen_at)}</span>
          </li>
        ))}
      </ul>
      <div className={styles.row}>
        <button type="button" className={styles.secondary} disabled={lock.isPending} onClick={() => lock.mutate()}>
          Lock this device
        </button>
        {confirming ? (
          <>
            <button
              type="button"
              className={styles.danger}
              disabled={revoke.isPending}
              aria-label="Confirm sign out all"
              onClick={() =>
                revoke.mutate(undefined, {
                  onSuccess: () => setConfirming(false),
                  onError: () => toast.show("Couldn't sign out. Check your connection."),
                })
              }
            >
              Yes, sign out everywhere
            </button>
            <button type="button" className={styles.secondary} onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </>
        ) : (
          <button type="button" className={styles.secondary} onClick={() => setConfirming(true)}>
            Sign out all devices
          </button>
        )}
      </div>
      {confirming && <p className={styles.muted}>This signs out every device, including this one.</p>}
    </section>
  );
}
