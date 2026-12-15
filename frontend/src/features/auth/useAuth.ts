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
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { setup_token: string; pin: string }) => api.post("/auth/setup", v),
    onSuccess: () => {
      // Drop the one-time token from the address bar before the gate re-renders (the setup
      // screen unmounts as soon as status refetches, which would skip component-level callbacks).
      const url = new URL(window.location.href);
      url.searchParams.delete("setup");
      window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
      return qc.invalidateQueries({ queryKey: authStatusKey });
    },
  });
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
