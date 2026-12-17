import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Category, Routine, RoutineDraft, RoutineInput, RoutineStats, RoutineStatus } from "../../api/types";
import { useToast } from "../../components/Toast";

export type RoutineAction = "pause" | "resume" | "archive" | "unarchive" | "delete";

export function useRoutines(status: RoutineStatus | "all", enabled = true) {
  return useQuery({
    queryKey: ["routines", status],
    queryFn: () => api.get<Routine[]>("/routines", { status }),
    enabled,
  });
}

export function useRoutine(id: string | undefined) {
  return useQuery({
    queryKey: ["routine", id],
    queryFn: () => api.get<Routine>(`/routines/${id}`),
    enabled: !!id,
  });
}

export function useRoutineStats(id: string | undefined) {
  return useQuery({
    queryKey: ["stats", "routine", id],
    queryFn: () => api.get<RoutineStats>(`/stats/routines/${id}`),
    enabled: !!id,
  });
}

export function useCategories() {
  return useQuery({ queryKey: ["categories"], queryFn: () => api.get<Category[]>("/categories") });
}

function useRefreshRoutines() {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: ["routines"] }),
      qc.invalidateQueries({ queryKey: ["routine"] }),
      qc.invalidateQueries({ queryKey: ["today"] }),
      qc.invalidateQueries({ queryKey: ["stats"] }),
    ]);
}

export function useSaveRoutine() {
  const refresh = useRefreshRoutines();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: RoutineInput }) =>
      id ? api.patch<Routine>(`/routines/${id}`, body) : api.post<Routine>("/routines", body),
    onSuccess: refresh,
  });
}

export function useRoutineAction() {
  const refresh = useRefreshRoutines();
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: RoutineAction }) =>
      action === "delete"
        ? api.del<void>(`/routines/${id}`)
        : api.post<Routine>(`/routines/${id}/${action}`).then(() => undefined),
    onSuccess: refresh,
  });
}

export function useReorder() {
  const qc = useQueryClient();
  const toast = useToast();
  const key = ["routines", "active"];
  return useMutation({
    mutationFn: (ids: string[]) => api.put<void>("/routines/order", { ids }),
    onMutate: async (ids) => {
      await qc.cancelQueries({ queryKey: key });
      qc.setQueryData<Routine[]>(key, (old) =>
        old ? ids.map((id) => old.find((r) => r.id === id)).filter((r): r is Routine => !!r) : old,
      );
    },
    onError: () => toast.show("Couldn't save the new order."),
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: ["routines"] });
      return qc.invalidateQueries({ queryKey: ["today"] });
    },
  });
}

export function useQuickAdd() {
  return useMutation({ mutationFn: (text: string) => api.post<RoutineDraft>("/ai/quick-add", { text }) });
}
