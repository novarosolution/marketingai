"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { AuthProvider } from "@/contexts/auth-context";
import { ClientProvider } from "@/contexts/client-context";
import { SubAccountProvider } from "@/contexts/sub-account-context";
import { ToastProvider } from "@/contexts/toast-context";
import { AgencyBrandingProvider } from "@/contexts/agency-branding-context";
import { ThemeProvider } from "@/contexts/theme-context";
import { ConfirmProvider } from "@/components/ui/modal";
import { PwaProvider } from "@/components/pwa/pwa-provider";
import { RealtimeSyncProvider } from "@/components/realtime/realtime-sync-provider";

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
      <ThemeProvider>
        <AuthProvider>
          <RealtimeSyncProvider>
          <AgencyBrandingProvider>
          <SubAccountProvider>
            <ClientProvider>
              <ToastProvider>
                <ConfirmProvider>
                  <PwaProvider>{children}</PwaProvider>
                </ConfirmProvider>
              </ToastProvider>
            </ClientProvider>
          </SubAccountProvider>
          </AgencyBrandingProvider>
          </RealtimeSyncProvider>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
