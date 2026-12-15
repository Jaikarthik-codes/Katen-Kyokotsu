import type { Badge } from "../../api/types";
import { BADGE_LABELS } from "./badges";
import styles from "../stats/stats.module.css";

export function BadgeGrid({ badges }: { badges: Badge[] }) {
  const earned = new Set(badges.map((b) => b.code));
  const codes = [...Object.keys(BADGE_LABELS), ...[...earned].filter((c) => !(c in BADGE_LABELS))];
  return (
    <ul className={styles.badges}>
      {codes.map((code) => (
        <li key={code} data-earned={earned.has(code)} className={styles.badge}>
          {BADGE_LABELS[code] ?? code}
        </li>
      ))}
    </ul>
  );
}
