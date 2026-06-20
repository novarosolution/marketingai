"use client";

import { PortalBrandingProvider } from "@/contexts/portal-branding-context";

export default function PortalLoginLayout({ children }: { children: React.ReactNode }) {
  return <PortalBrandingProvider>{children}</PortalBrandingProvider>;
}
