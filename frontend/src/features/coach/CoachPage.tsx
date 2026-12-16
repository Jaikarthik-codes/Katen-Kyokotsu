import { GoalPlanner } from "./GoalPlanner";
import { ReviewList } from "./ReviewList";
import styles from "./coach.module.css";

export function CoachPage() {
  return (
    <main className={styles.page}>
      <h1 className={styles.title}>Coach</h1>
      <ReviewList />
      <GoalPlanner />
    </main>
  );
}
