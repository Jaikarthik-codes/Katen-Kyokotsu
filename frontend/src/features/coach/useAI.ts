import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { AIReview, RoutineDraft } from "../../api/types";

export function useReviews() {
  return useQuery({ queryKey: ["ai", "reviews"], queryFn: () => api.get<AIReview[]>("/ai/reviews") });
}

export function useGenerateReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<AIReview>("/ai/reviews/generate", {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ai", "reviews"] }),
  });
}

export function usePlan() {
  return useMutation({
    mutationFn: (goal: string) => api.post<{ drafts: RoutineDraft[] }>("/ai/plan", { goal }),
  });
}
