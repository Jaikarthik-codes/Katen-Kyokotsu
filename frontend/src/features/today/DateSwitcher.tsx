import { ChevronLeft, ChevronRight } from "lucide-react";
import styles from "./TodayPage.module.css";

interface Props {
  canGoNext: boolean;
  isPast: boolean;
  onPrevious: () => void;
  onNext: () => void;
  onToday: () => void;
}

export function DateSwitcher({ canGoNext, isPast, onPrevious, onNext, onToday }: Props) {
  return (
    <div className={styles.switcher}>
      <button type="button" className={styles.navButton} aria-label="Previous day" onClick={onPrevious}>
        <ChevronLeft size={20} aria-hidden="true" />
      </button>
      {isPast ? (
        <button type="button" className={styles.backToday} onClick={onToday}>
          Back to today
        </button>
      ) : null}
      <button type="button" className={styles.navButton} aria-label="Next day" disabled={!canGoNext} onClick={onNext}>
        <ChevronRight size={20} aria-hidden="true" />
      </button>
    </div>
  );
}
