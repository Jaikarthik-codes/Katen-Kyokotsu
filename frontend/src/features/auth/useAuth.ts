import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client";
import { authStatusKey } from "../../api/queryClient";
import type { AuthStatus } from "../../api/types";

export function useAuthStatus() {
  return useQuery({ queryKey: authStatusKey, queryFn: () => api.get<AuthStatus>("/auth/status"), staleTime: 0 });
}

function useAuthMutation<V>(fn: (v: V) => Promise<unknown>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => qc.invalidateQueries({ queryKey: authStatusKey }),
  });
}

export function useSetup() {
  return useAuthMutation((v: { setup_token: string; pin: string }) => api.post("/auth/setup", v));
}

export function useUnlock() {
  return useAuthMutation((v: { pin: string }) => api.post("/auth/unlock", v));
}

export function useLock() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post("/auth/lock"),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: authStatusKey });
      // Drop cached data from the unlocked session.
      qc.removeQueries({ predicate: (q) => q.queryKey[0] !== "auth" });
    },
  });
}
