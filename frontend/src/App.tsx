import { useEffect } from "react";
import { AuthGate } from "./features/auth/AuthGate";
import { BottomNav } from "./components/BottomNav";
import { useSettings } from "./features/settings/useSettings";
import { AppRoutes } from "./routes";
import { applyTheme } from "./theme/applyTheme";
import { themeTokensFor } from "./theme/themes";

function AppContent() {
  // Settings may be unavailable (still loading, or locked): the default theme applies then.
  const { data: settings } = useSettings();
  useEffect(() => {
    applyTheme(themeTokensFor(settings));
  }, [settings]);

  return (
    <>
      <div className="page">
        <AppRoutes />
      </div>
      <BottomNav />
    </>
  );
}

export function App() {
  return (
    <AuthGate>
      <AppContent />
    </AuthGate>
  );
}
