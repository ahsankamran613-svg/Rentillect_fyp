"use client";

/**
 * Rentillect — Global TanStack React Query Provider
 *
 * Enables stale-while-revalidate caching across dashboard pages, public
 * discovery filters, and lease workspace tabs so route and tab switches
 * render immediately from cache while refreshing silently in the background.
 */

import { useState, type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

export function QueryProvider({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000, // 1 minute fresh — instant tab & route switches
            gcTime: 10 * 60 * 1000, // Keep inactive query data warm for 10 minutes
            refetchOnWindowFocus: false,
            retry: 1,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}
