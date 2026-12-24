"use client";

import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { Toaster } from "sonner";

import { ApiError } from "@/lib/api";

function createQueryClient() {
  const queryClient: QueryClient = new QueryClient({
    queryCache: new QueryCache({
      onError: (error) => {
        // the session ended, so show the sign-in page
        if (error instanceof ApiError && error.status === 401) queryClient.setQueryData(["me"], null);
      },
    }),
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        // a 401 or 404 won't change by asking again
        retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status < 500),
      },
    },
  });
  return queryClient;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(createQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <Toaster
        theme="light"
        position="bottom-right"
        toastOptions={{
          classNames: {
            toast: "!rounded-2xl !border-line !bg-surface !font-sans !text-base !text-ink !shadow-float",
            description: "!text-ink-muted",
          },
        }}
      />
    </QueryClientProvider>
  );
}
