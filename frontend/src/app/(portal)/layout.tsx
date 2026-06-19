"use client";

import { PortalAuthGuard } from "@/components/portal/portal-auth-guard";
import { PortalShell } from "@/components/portal/portal-shell";
import { PortalBrandingProvider } from "@/contexts/portal-branding-context";

export default function PortalLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalAuthGuard>
      <PortalBrandingProvider>
        <PortalShell>{children}</PortalShell>
      </PortalBrandingProvider>
    </PortalAuthGuard>
  );
}
