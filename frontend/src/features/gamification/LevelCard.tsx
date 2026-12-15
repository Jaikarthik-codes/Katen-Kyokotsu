import { useGamification } from "./useGamification";
import styles from "../stats/stats.module.css";

export function LevelCard() {
  const { data } = useGamification();
  if (!data) return null;
  return (
    <section className={styles.card} aria-label="Level">
      <h3 className={styles.cardTitle}>Level {data.level}</h3>
      <div
        role="progressbar"
        aria-label="XP progress"
        aria-valuemin={0}
        aria-valuenow={data.xp_into_level}
        aria-valuemax={data.xp_for_next_level}
        className={styles.track}
      >
        <div
          className={styles.fill}
          style={{ width: `${data.xp_for_next_level ? Math.min(100, (data.xp_into_level / data.xp_for_next_level) * 100) : 0}%` }}
        />
      </div>
      <p className={styles.muted}>
        {data.xp_into_level} / {data.xp_for_next_level} XP · {data.completions} completions
      </p>
    </section>
  );
}
