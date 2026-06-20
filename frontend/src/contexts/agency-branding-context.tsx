"use client";

import { createContext, useContext, useEffect, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { publicFetch } from "@/lib/public-api";
import { useAuth } from "@/contexts/auth-context";

export interface AgencyBranding {
  productName: string;
  supportEmail: string;
  logoLightUrl: string;
  logoDarkUrl: string;
  faviconUrl: string;
  primaryColor: string;
  accentColor: string;
  emailFromName: string;
  emailFromAddress: string;
  emailFromEffective: string;
  portalCustomDomain: string;
  portalCustomDomainVerified: boolean;
  hideVendorBranding: boolean;
  dnsRecords?: { type: string; name: string; value: string; purpose?: string }[];
}

const DEFAULTS: AgencyBranding = {
  productName: "Marketing Command Center",
  supportEmail: "",
  logoLightUrl: "",
  logoDarkUrl: "",
  faviconUrl: "",
  primaryColor: "#2a6bff",
  accentColor: "#22d3ff",
  emailFromName: "",
  emailFromAddress: "",
  emailFromEffective: "",
  portalCustomDomain: "",
  portalCustomDomainVerified: false,
  hideVendorBranding: true,
};

const AgencyBrandingContext = createContext<AgencyBranding>(DEFAULTS);

function applyThemeVars(b: AgencyBranding) {
  const root = document.documentElement;
  root.style.setProperty("--accent-royal", b.primaryColor);
  root.style.setProperty("--accent-cyan", b.accentColor);
  root.style.setProperty("--brand-primary", b.primaryColor);
  root.style.setProperty("--brand-accent", b.accentColor);
  root.style.setProperty(
    "--gradient-accent",
    `linear-gradient(120deg, ${b.accentColor}, ${b.primaryColor})`
  );
  if (b.faviconUrl) {
    let link = document.querySelector<HTMLLinkElement>("link[rel='icon']");
    if (!link) {
      link = document.createElement("link");
      link.rel = "icon";
      document.head.appendChild(link);
    }
    link.href = b.faviconUrl;
  }
  document.title = `${b.productName} — Marketing Command Center`;
}

export function AgencyBrandingProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();

  const { data: authed } = useQuery({
    queryKey: ["agency-branding"],
    queryFn: async () => {
      const { data } = await api.get<AgencyBranding>("/settings/branding");
      return data;
    },
    enabled: !!user && user.role === "founder",
    retry: false,
  });

  const { data: publicBrand } = useQuery({
    queryKey: ["agency-branding-public"],
    queryFn: () => publicFetch<AgencyBranding>("/branding/agency"),
    retry: false,
    staleTime: 60_000,
  });

  const branding = authed || publicBrand || DEFAULTS;

  useEffect(() => {
    applyThemeVars(branding);
  }, [branding]);

  const value = useMemo(() => branding, [branding]);

  return (
    <AgencyBrandingContext.Provider value={value}>{children}</AgencyBrandingContext.Provider>
  );
}

export function useAgencyBranding() {
  return useContext(AgencyBrandingContext);
}

export function applyBrandingPreview(b: Partial<AgencyBranding>) {
  applyThemeVars({ ...DEFAULTS, ...b });
}
