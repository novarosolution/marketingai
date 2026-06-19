"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { publicFetch } from "@/lib/public-api";

export interface PortalBranding {
  clientId: string;
  businessName: string;
  slug: string;
  brandName: string;
  logoUrl: string;
  accentColor: string;
  secondaryColor: string;
  features: {
    dashboards?: boolean;
    reports?: boolean;
    approvals?: boolean;
    invoices?: boolean;
    messaging?: boolean;
  };
}

const PortalBrandingContext = createContext<PortalBranding | null>(null);

export function PortalBrandingProvider({ children }: { children: React.ReactNode }) {
  const [hostSlug, setHostSlug] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setHostSlug(params.get("portalSlug") || params.get("portalHost") || "");
  }, []);

  const { data: authedBranding } = useQuery({
    queryKey: ["portal-branding-auth"],
    queryFn: async () => {
      const { data } = await api.get<PortalBranding>("/portal/branding");
      return data;
    },
    retry: false,
  });

  const { data: publicBranding } = useQuery({
    queryKey: ["portal-branding-public", hostSlug],
    queryFn: async () => {
      const host = new URLSearchParams(window.location.search).get("portalHost");
      const q = host
        ? `?host=${encodeURIComponent(host)}`
        : hostSlug
          ? `?slug=${encodeURIComponent(hostSlug)}`
          : "";
      return publicFetch<PortalBranding>(`/portal/branding${q}`);
    },
    enabled: !authedBranding && !!hostSlug,
    retry: false,
  });

  const branding = authedBranding || publicBranding || null;

  useEffect(() => {
    if (!branding) return;
    const root = document.documentElement;
    root.style.setProperty("--portal-accent", branding.accentColor);
    root.style.setProperty("--portal-secondary", branding.secondaryColor);
  }, [branding]);

  const value = useMemo(() => branding, [branding]);

  return (
    <PortalBrandingContext.Provider value={value}>{children}</PortalBrandingContext.Provider>
  );
}

export function usePortalBranding() {
  return useContext(PortalBrandingContext);
}
