import { NavLink } from "react-router-dom";
import { CalendarCheck, ChartColumn, NotebookPen, Settings, Sparkles } from "lucide-react";
import styles from "./BottomNav.module.css";

const ITEMS = [
  { to: "/", label: "Today", Icon: CalendarCheck },
  { to: "/stats", label: "Stats", Icon: ChartColumn },
  { to: "/coach", label: "Coach", Icon: Sparkles },
  { to: "/journal", label: "Journal", Icon: NotebookPen },
  { to: "/settings", label: "Settings", Icon: Settings },
] as const;

export function BottomNav() {
  return (
    <nav className={styles.nav} aria-label="Main">
      {ITEMS.map(({ to, label, Icon }) => (
        <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? `${styles.link} ${styles.active}` : styles.link)}>
          <Icon size={22} aria-hidden="true" />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
  );
}
