import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Gamification } from "../../api/types";

export function useGamification() {
  return useQuery({ queryKey: ["gamification"], queryFn: () => api.get<Gamification>("/gamification") });
}
