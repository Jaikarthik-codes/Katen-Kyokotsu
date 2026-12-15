import type { ReactNode } from "react";
import { LockScreen } from "./LockScreen";
import { SetupScreen } from "./SetupScreen";
import { useAuthStatus } from "./useAuth";
import styles from "./auth.module.css";

export function AuthGate({ children }: { children: ReactNode }) {
  const { data, isError, refetch } = useAuthStatus();
  if (isError && !data) {
    return (
      <main className={styles.screen}>
        <p role="alert">Couldn't reach the server. Check your connection.</p>
        <button type="button" onClick={() => void refetch()}>Retry</button>
      </main>
    );
  }
  if (!data) return <main className={styles.screen} aria-busy="true" />;
  if (!data.pin_set) return <SetupScreen />;
  if (!data.unlocked) return <LockScreen />;
  return <>{children}</>;
}
