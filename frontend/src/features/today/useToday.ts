import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { DayStat, EntryWriteResult, SkipReason, TodayResponse } from "../../api/types";
import { useToast } from "../../components/Toast";
import { useBadgeToasts } from "../gamification/BadgeToast";

export const SAVE_ERROR = "Couldn't save. Check your connection.";

export function todayKey(date?: string) {
  return ["today", date ?? "current"] as const;
}

/**
 * `date` omitted means "the server's current day". While another date loads, the previous
 * response stays in `data` (check its own `date`), so switching days doesn't blank the page.
 */
export function useToday(date?: string) {
  return useQuery({
    queryKey: todayKey(date),
    queryFn: () => api.get<TodayResponse>("/today", date ? { date } : undefined),
    placeholderData: keepPreviousData,
  });
}

export function useWeekStats(from: string, to: string, enabled: boolean) {
  return useQuery({
    queryKey: ["stats", "heatmap", from, to],
    queryFn: () => api.get<DayStat[]>("/stats/heatmap", { from, to }),
    enabled,
  });
}

export interface EntryWrite {
  done?: boolean;
  value?: number;
  logged_time?: string;
  skipped?: boolean;
  skip_reason?: SkipReason | null;
  note?: string | null;
}

interface Target {
  routineId: string;
  date: string;
}

/** Shared success/error handling. The returned promises keep the mutation pending until today is refetched. */
function useWriteHandlers() {
  const qc = useQueryClient();
  const toast = useToast();
  const announce = useBadgeToasts();

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["stats"] });
    void qc.invalidateQueries({ queryKey: ["gamification"] });
    return qc.invalidateQueries({ queryKey: ["today"] });
  };

  return {
    onSuccess: (result?: EntryWriteResult | void) => {
      if (result?.new_badges?.length) announce(result.new_badges);
      return refresh();
    },
    onError: () => {
      toast.show(SAVE_ERROR);
      return qc.invalidateQueries({ queryKey: ["today"] });
    },
  };
}

export function useEntryMutation() {
  const handlers = useWriteHandlers();
  return useMutation({
    mutationFn: ({ routineId, date, body }: Target & { body: EntryWrite }) =>
      api.put<EntryWriteResult>(`/entries/${routineId}/${date}`, body),
    ...handlers,
  });
}

export function useTimer() {
  const handlers = useWriteHandlers();
  return useMutation({
    mutationFn: ({ routineId, date, action }: Target & { action: "start" | "stop" }) =>
      api.post<EntryWriteResult>(`/entries/${routineId}/${date}/timer/${action}`),
    ...handlers,
  });
}

export function useClearEntry() {
  const handlers = useWriteHandlers();
  return useMutation({
    mutationFn: ({ routineId, date }: Target) => api.del<void>(`/entries/${routineId}/${date}`),
    ...handlers,
  });
}
