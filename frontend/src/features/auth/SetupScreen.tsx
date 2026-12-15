import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import { useSetup } from "./useAuth";
import styles from "./auth.module.css";

export function SetupScreen() {
  const [params] = useSearchParams();
  const token = params.get("setup");
  const setup = useSetup();
  const [pin, setPin] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!token) {
    return (
      <main className={styles.screen}>
        <h1>Welcome</h1>
        <p>Open the setup link you were given.</p>
      </main>
    );
  }

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (pin.length < 6 || pin.length > 64) return setError("PIN must be 6 to 64 characters");
    if (pin !== confirm) return setError("PINs don't match");
    setError(null);
    setup.mutate(
      { setup_token: token, pin },
      {
        onSuccess: () => {
          const url = new URL(window.location.href);
          url.searchParams.delete("setup");
          window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
        },
        onError: (err) =>
          setError(
            err instanceof ApiError && err.code === "setup_not_allowed"
              ? "This setup link isn't valid."
              : err instanceof ApiError && err.code === "already_set"
                ? "A PIN is already set."
                : "Couldn't set the PIN. Try again.",
          ),
      },
    );
  };

  return (
    <main className={styles.screen}>
      <h1>Set your PIN</h1>
      <form onSubmit={submit} className={styles.form}>
        <label>
          PIN
          <input type="password" autoComplete="new-password" value={pin} onChange={(e) => setPin(e.target.value)} />
        </label>
        <label>
          Confirm PIN
          <input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </label>
        {error && <p role="alert">{error}</p>}
        <button type="submit" disabled={setup.isPending}>Set PIN</button>
      </form>
    </main>
  );
}
