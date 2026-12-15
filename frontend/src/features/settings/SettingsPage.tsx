import { CategoriesSection } from "./CategoriesSection";
import { DataSection } from "./DataSection";
import { NotificationsSection } from "./NotificationsSection";
import { ProfileSection } from "./ProfileSection";
import { SecuritySection } from "./SecuritySection";
import { ThemeSection } from "./ThemeSection";
import { useSettings } from "./useSettings";
import styles from "./settings.module.css";

export function SettingsPage() {
  const { isPending, isError } = useSettings();
  return (
    <main className={styles.page}>
      <h1 className={styles.title}>Settings</h1>
      {isError && <p role="alert">Couldn't load settings. Check your connection.</p>}
      {isPending ? (
        <p className={styles.muted}>Loading…</p>
      ) : (
        <>
          <ProfileSection />
          <ThemeSection />
          <CategoriesSection />
          <NotificationsSection />
          <SecuritySection />
          <DataSection />
        </>
      )}
    </main>
  );
}
