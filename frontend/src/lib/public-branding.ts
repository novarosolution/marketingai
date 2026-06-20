/** Client/agency branding for public and portal surfaces. */

export interface PublicBrandingBundle {
  brandName: string;
  productName?: string;
  supportEmail?: string;
  logoUrl: string;
  logoLightUrl?: string;
  logoDarkUrl?: string;
  faviconUrl?: string;
  primaryColor: string;
  accentColor: string;
  secondaryColor?: string;
  hideVendorBranding?: boolean;
  source?: string;
}

export function applyPublicBrandingCss(branding: PublicBrandingBundle | null | undefined) {
  if (!branding) return;
  const root = document.documentElement;
  const primary = branding.primaryColor || "#2a6bff";
  const accent = branding.accentColor || "#22d3ff";
  root.style.setProperty("--accent-royal", primary);
  root.style.setProperty("--accent-cyan", accent);
  root.style.setProperty("--brand-primary", primary);
  root.style.setProperty("--brand-accent", accent);
  root.style.setProperty("--portal-accent", primary);
  root.style.setProperty(
    "--gradient-accent",
    `linear-gradient(120deg, ${accent}, ${primary})`
  );
  if (branding.faviconUrl) {
    let link = document.querySelector<HTMLLinkElement>("link[rel='icon']");
    if (!link) {
      link = document.createElement("link");
      link.rel = "icon";
      document.head.appendChild(link);
    }
    link.href = branding.faviconUrl;
  }
}

export function vendorAttribution(branding: PublicBrandingBundle | null | undefined): string | null {
  if (!branding || branding.hideVendorBranding !== false) return null;
  return branding.productName ? `Powered by ${branding.productName}` : null;
}

export function brandLogoUrl(branding: PublicBrandingBundle | null | undefined): string {
  if (!branding) return "";
  return branding.logoUrl || branding.logoDarkUrl || branding.logoLightUrl || "";
}
