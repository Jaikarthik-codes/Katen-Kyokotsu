import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { DayStat, Overview } from "../../api/types";

export { useRoutineStats } from "../routines/useRoutines";

export function useOverview(period: "week" | "month", date?: string) {
  return useQuery({
    queryKey: ["stats", "overview", period, date],
    queryFn: () => api.get<Overview>("/stats/overview", date ? { period, date } : { period }),
  });
}

export function useHeatmap(from: string | undefined, to: string | undefined) {
  return useQuery({
    queryKey: ["stats", "heatmap", from, to],
    queryFn: () => api.get<DayStat[]>("/stats/heatmap", { from: from!, to: to! }),
    enabled: !!from && !!to,
  });
}
