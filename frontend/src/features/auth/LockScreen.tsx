import { useState, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import { useUnlock } from "./useAuth";
import styles from "./auth.module.css";

function messageFor(err: unknown): string {
  if (err instanceof ApiError) {
    const details = (err.details ?? {}) as { attempts_left?: number; retry_after_seconds?: number };
    if (err.code === "wrong_pin" && typeof details.attempts_left === "number") {
      // The backend locks the PIN on the wrong attempt that uses up the last try.
      if (details.attempts_left <= 0) return "Too many tries. Try again later.";
      return `Wrong PIN. ${details.attempts_left} ${details.attempts_left === 1 ? "try" : "tries"} left.`;
    }
    if (err.code === "too_many_attempts" && typeof details.retry_after_seconds === "number") {
      return `Too many tries. Try again in ${Math.ceil(details.retry_after_seconds / 60)} min.`;
    }
    if (err.code === "wrong_pin") return "Wrong PIN.";
  }
  return "Couldn't unlock. Check your connection.";
}

export function LockScreen() {
  const unlock = useUnlock();
  const [pin, setPin] = useState("");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!pin) return;
    unlock.mutate({ pin }, { onError: () => setPin("") });
  };

  return (
    <main className={styles.screen}>
      <h1>Locked</h1>
      <form onSubmit={submit} className={styles.form}>
        <label>
          PIN
          <input type="password" autoComplete="current-password" value={pin} onChange={(e) => setPin(e.target.value)} />
        </label>
        {unlock.isError && <p role="alert">{messageFor(unlock.error)}</p>}
        <button type="submit" disabled={unlock.isPending}>Unlock</button>
      </form>
    </main>
  );
}
