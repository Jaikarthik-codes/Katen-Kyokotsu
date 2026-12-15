export const BADGE_LABELS: Record<string, string> = {
  first_completion: "First step",
  completions_100: "100 completions",
  perfect_day: "Perfect day",
  perfect_week: "Perfect week",
  streak_3: "3-day streak",
  streak_7: "7-day streak",
  streak_14: "14-day streak",
  streak_30: "30-day streak",
  streak_60: "60-day streak",
  streak_100: "100-day streak",
  streak_365: "365-day streak",
  journal_streak_7: "7 days of journaling",
};

export function badgeLabel(code: string): string {
  return BADGE_LABELS[code] ?? code;
}
