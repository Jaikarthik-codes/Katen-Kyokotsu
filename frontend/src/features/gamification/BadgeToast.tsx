import { useCallback } from "react";
import { Award } from "lucide-react";
import type { Badge } from "../../api/types";
import { useToast } from "../../components/Toast";
import { badgeLabel } from "./badges";

export function BadgeToast({ badge }: { badge: Badge }) {
  return (
    <>
      <Award size={20} aria-hidden="true" />
      <span>
        <strong>{badgeLabel(badge.code)}</strong>
        {badge.routine_name ? <small> {badge.routine_name}</small> : null}
      </span>
    </>
  );
}

/** Returns a function that shows one toast per newly earned badge. */
export function useBadgeToasts() {
  const toast = useToast();
  return useCallback(
    (badges: Badge[]) => {
      for (const badge of badges) toast.show(<BadgeToast badge={badge} />);
    },
    [toast],
  );
}
