"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { publicFetch } from "@/lib/public-api";
import { applyPublicBrandingCss } from "@/lib/public-branding";

export interface PortalBranding {
  clientId: string;
  businessName: string;
  slug: string;
  brandName: string;
  productName?: string;
  supportEmail?: string;
  logoUrl: string;
  logoLightUrl?: string;
  logoDarkUrl?: string;
  faviconUrl?: string;
  accentColor: string;
  secondaryColor: string;
  primaryColor?: string;
  hideVendorBranding?: boolean;
  features: {
    dashboards?: boolean;
    reports?: boolean;
    approvals?: boolean;
    invoices?: boolean;
    messaging?: boolean;
  };
}

const PortalBrandingContext = createContext<PortalBranding | null>(null);

function mapAgencyToPortal(data: {
  productName: string;
  supportEmail?: string;
  logoDarkUrl?: string;
  logoLightUrl?: string;
  faviconUrl?: string;
  primaryColor: string;
  accentColor: string;
  hideVendorBranding?: boolean;
}): PortalBranding {
  return {
    clientId: "",
    businessName: data.productName,
    slug: "",
    brandName: data.productName,
    productName: data.productName,
    supportEmail: data.supportEmail,
    logoUrl: data.logoDarkUrl || data.logoLightUrl || "",
    logoDarkUrl: data.logoDarkUrl,
    logoLightUrl: data.logoLightUrl,
    faviconUrl: data.faviconUrl,
    accentColor: data.accentColor,
    secondaryColor: data.accentColor,
    primaryColor: data.primaryColor,
    hideVendorBranding: data.hideVendorBranding,
    features: {
      dashboards: true,
      reports: true,
      approvals: true,
      invoices: true,
      messaging: true,
    },
  };
}

export function PortalBrandingProvider({ children }: { children: React.ReactNode }) {
  const [hostSlug, setHostSlug] = useState("");
  const [onLoginPage, setOnLoginPage] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setHostSlug(
      params.get("portalSlug") || params.get("slug") || params.get("portalHost") || ""
    );
    setOnLoginPage(window.location.pathname === "/portal/login");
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
      const params = new URLSearchParams(window.location.search);
      const host = params.get("portalHost");
      const slug = params.get("portalSlug") || params.get("slug") || hostSlug;
      if (host) {
        return publicFetch<PortalBranding>(`/portal/branding?host=${encodeURIComponent(host)}`);
      }
      if (slug) {
        return publicFetch<PortalBranding>(`/portal/branding?slug=${encodeURIComponent(slug)}`);
      }
      return null;
    },
    enabled: !authedBranding && !!hostSlug,
    retry: false,
  });

  const { data: agencyFallback } = useQuery({
    queryKey: ["portal-branding-agency-fallback"],
    queryFn: async () => {
      const data = await publicFetch<{
        productName: string;
        supportEmail?: string;
        logoDarkUrl?: string;
        logoLightUrl?: string;
        faviconUrl?: string;
        primaryColor: string;
        accentColor: string;
        hideVendorBranding?: boolean;
      }>("/branding/agency");
      return mapAgencyToPortal(data);
    },
    enabled: !authedBranding && !publicBranding && onLoginPage,
    retry: false,
  });

  const branding = authedBranding || publicBranding || agencyFallback || null;

  useEffect(() => {
    if (!branding) return;
    applyPublicBrandingCss({
      brandName: branding.brandName,
      logoUrl: branding.logoUrl,
      primaryColor: branding.primaryColor || branding.accentColor,
      accentColor: branding.accentColor,
      secondaryColor: branding.secondaryColor,
      faviconUrl: branding.faviconUrl,
      productName: branding.productName,
      hideVendorBranding: branding.hideVendorBranding,
      supportEmail: branding.supportEmail,
    });
    if (branding.brandName) {
      document.title = `${branding.brandName} — Client Portal`;
    }
  }, [branding]);

  const value = useMemo(() => branding, [branding]);

  return (
    <PortalBrandingContext.Provider value={value}>{children}</PortalBrandingContext.Provider>
  );
}

export function usePortalBranding() {
  return useContext(PortalBrandingContext);
}
