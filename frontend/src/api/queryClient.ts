import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { ApiError } from "./client";

export const authStatusKey = ["auth", "status"] as const;

export function createQueryClient({ retryNetwork = true }: { retryNetwork?: boolean } = {}): QueryClient {
  // Any protected call answering 401 "locked" means the session is gone: re-check auth status,
  // which brings back the lock screen.
  const onError = (error: unknown) => {
    if (error instanceof ApiError && error.status === 401 && error.code === "locked") {
      void client.invalidateQueries({ queryKey: authStatusKey });
    }
  };
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Don't retry auth or other client errors; retry flaky network once.
        retry: retryNetwork ? (count, error) => !(error instanceof ApiError && error.status !== 0) && count < 1 : false,
      },
      mutations: { retry: false },
    },
  });
  return client;
}

export const queryClient = createQueryClient();
