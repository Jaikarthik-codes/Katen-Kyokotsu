import { Route, Routes } from "react-router-dom";
import { CoachPage } from "./features/coach/CoachPage";
import { JournalPage } from "./features/journal/JournalPage";
import { RoutineDetailPage } from "./features/routines/RoutineDetailPage";
import { RoutineFormPage } from "./features/routines/RoutineFormPage";
import { RoutinesPage } from "./features/routines/RoutinesPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { StatsPage } from "./features/stats/StatsPage";
import { TodayPage } from "./features/today/TodayPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<TodayPage />} />
      <Route path="/routines" element={<RoutinesPage />} />
      <Route path="/routines/new" element={<RoutineFormPage />} />
      <Route path="/routines/:id" element={<RoutineDetailPage />} />
      <Route path="/routines/:id/edit" element={<RoutineFormPage />} />
      <Route path="/stats" element={<StatsPage />} />
      <Route path="/coach" element={<CoachPage />} />
      <Route path="/journal" element={<JournalPage />} />
      <Route path="/settings" element={<SettingsPage />} />
    </Routes>
  );
}
