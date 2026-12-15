import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Settings } from "../../api/types";

export const settingsKey = ["settings"] as const;

export function useSettings() {
  return useQuery({ queryKey: settingsKey, queryFn: () => api.get<Settings>("/settings") });
}
