import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../../api/client";
import type { Journal, JournalWriteResult } from "../../api/types";
import { useToast } from "../../components/Toast";
import { useBadgeToasts } from "../gamification/BadgeToast";
import { SAVE_ERROR } from "../today/useToday";

export interface JournalBody {
  mood: number | null;
  energy: number | null;
  sleep_hours: number | null;
  note: string | null;
}

export interface JournalDay {
  date: string;
  /** `null` when that day has no entry (any 404). */
  entry: Journal | null;
}

/**
 * The entry for a date. While another date loads, the previous day stays in `data`, tagged
 * with its own `date`, so switching days doesn't blank the page or mix up days.
 */
export function useJournalDay(date: string | undefined) {
  return useQuery({
    queryKey: ["journal", date],
    queryFn: async (): Promise<JournalDay> => {
      try {
        return { date: date!, entry: await api.get<Journal>(`/journal/${date}`) };
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return { date: date!, entry: null };
        throw e;
      }
    },
    enabled: !!date,
    placeholderData: keepPreviousData,
  });
}

export function useJournalList(from: string | undefined, to: string | undefined) {
  return useQuery({
    queryKey: ["journal", "list", from, to],
    queryFn: () => api.get<Journal[]>("/journal", { from: from!, to: to! }),
    enabled: !!from && !!to,
  });
}

export function useSaveJournal() {
  const qc = useQueryClient();
  const toast = useToast();
  const announce = useBadgeToasts();
  return useMutation({
    mutationFn: ({ date, body }: { date: string; body: JournalBody }) =>
      api.put<JournalWriteResult>(`/journal/${date}`, body),
    onSuccess: (result) => {
      if (result.new_badges?.length) announce(result.new_badges);
      void qc.invalidateQueries({ queryKey: ["gamification"] });
      return qc.invalidateQueries({ queryKey: ["journal"] });
    },
    onError: () => {
      toast.show(SAVE_ERROR);
      return qc.invalidateQueries({ queryKey: ["journal"] });
    },
  });
}
