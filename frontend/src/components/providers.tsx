"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { AuthProvider } from "@/contexts/auth-context";
import { ClientProvider } from "@/contexts/client-context";
import { SubAccountProvider } from "@/contexts/sub-account-context";
import { ToastProvider } from "@/contexts/toast-context";
import { ConfirmProvider } from "@/components/ui/modal";

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000,
            gcTime: 10 * 60 * 1000,
            retry: 1,
            refetchOnWindowFocus: true,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <SubAccountProvider>
          <ClientProvider>
            <ToastProvider>
              <ConfirmProvider>{children}</ConfirmProvider>
            </ToastProvider>
          </ClientProvider>
        </SubAccountProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
