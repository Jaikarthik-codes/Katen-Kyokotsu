import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./client";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Don't retry auth or other client errors; retry flaky network once.
      retry: (count, error) => !(error instanceof ApiError && error.status !== 0) && count < 1,
    },
  },
});
