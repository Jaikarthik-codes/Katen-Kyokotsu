import { aiErrorMessage } from "../../api/aiErrors";
import { ApiError } from "../../api/client";
import { useGenerateReview, useReviews } from "./useAI";
import styles from "./coach.module.css";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function parts(iso: string): { day: number; month: string } {
  const [, m, d] = iso.split("-").map(Number);
  return { day: d, month: MONTHS[m - 1] };
}

/** "7–13 Dec", or "30 Nov–6 Dec" across months. */
export function periodLabel(start: string, end: string): string {
  const s = parts(start);
  const e = parts(end);
  return s.month === e.month ? `${s.day}–${e.day} ${e.month}` : `${s.day} ${s.month}–${e.day} ${e.month}`;
}

export function ReviewList() {
  const reviews = useReviews();
  const generate = useGenerateReview();

  return (
    <section className={styles.section} aria-labelledby="reviews-h">
      <h2 id="reviews-h" className={styles.heading}>
        Weekly reviews
      </h2>
      <button type="button" className={styles.button} disabled={generate.isPending} onClick={() => generate.mutate()}>
        {generate.isPending ? "Writing…" : "Write last week's review"}
      </button>
      {generate.isError && (
        <p role="alert" className={styles.error}>
          {generate.error instanceof ApiError && generate.error.code === "invalid_date"
            ? "Last week isn't over yet — try again after it ends."
            : aiErrorMessage(generate.error)}
        </p>
      )}
      {reviews.isError && (
        <p role="alert" className={styles.error}>
          Couldn't load reviews.
        </p>
      )}
      {reviews.data?.length === 0 && <p className={styles.muted}>No reviews yet.</p>}
      {reviews.data?.map((r) => (
        <article key={r.id} className={styles.card}>
          <h3 className={styles.period}>{periodLabel(r.period_start, r.period_end)}</h3>
          {r.content
            .split("\n")
            .filter((line) => line.trim() !== "")
            .map((line, i) => (
              <p key={i} className={styles.para}>
                {line}
              </p>
            ))}
        </article>
      ))}
    </section>
  );
}
