"use client";

import { useState } from "react";
import { useAuth } from "@/contexts/auth-context";
import { usePortalBranding } from "@/contexts/portal-branding-context";
import { Btn } from "@/components/ui/btn";
import { brandLogoUrl, vendorAttribution } from "@/lib/public-branding";

export default function PortalLoginPage() {
  const { loginPortal, loading } = useAuth();
  const branding = usePortalBranding();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await loginPortal(email, password);
    } catch {
      setError("Invalid email or password");
    } finally {
      setSubmitting(false);
    }
  }

  const logo = brandLogoUrl(
    branding
      ? {
          brandName: branding.brandName,
          logoUrl: branding.logoUrl,
          logoDarkUrl: branding.logoDarkUrl,
          logoLightUrl: branding.logoLightUrl,
          primaryColor: branding.primaryColor || branding.accentColor,
          accentColor: branding.accentColor,
        }
      : null
  );
  const accent = branding?.primaryColor || branding?.accentColor || "var(--accent-royal)";
  const attribution = vendorAttribution(
    branding
      ? {
          brandName: branding.brandName,
          logoUrl: branding.logoUrl,
          primaryColor: branding.primaryColor || branding.accentColor,
          accentColor: branding.accentColor,
          productName: branding.productName,
          hideVendorBranding: branding.hideVendorBranding,
        }
      : null
  );

  if (loading) {
    return (
      <div
        className="flex min-h-screen items-center justify-center bg-navy-deep"
        data-testid="portal-login-loading"
      >
        <div
          className="h-8 w-8 animate-spin rounded-full border-2 border-t-transparent"
          style={{ borderColor: `${accent}66`, borderTopColor: "transparent" }}
          role="status"
          aria-label="Loading"
        />
      </div>
    );
  }

  return (
    <main
      id="main-content"
      className="flex min-h-screen flex-col items-center justify-center bg-navy-deep px-4 py-10"
      data-testid="portal-login-page"
    >
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm rounded-card-lg border border-border-hairline bg-navy-base/80 p-8 shadow-glow space-y-4"
        data-testid="portal-login-form"
      >
        <div className="text-center space-y-2">
          {logo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={logo} alt="" className="mx-auto h-12 max-w-[180px] object-contain" />
          ) : (
            <div
              className="mx-auto flex h-12 w-12 items-center justify-center rounded-card font-heading text-lg font-bold text-navy-deep"
              style={{ background: accent }}
              aria-hidden
            >
              {(branding?.brandName || "P").charAt(0)}
            </div>
          )}
          <p className="font-heading text-xl font-bold">
            {branding?.brandName || "Client Portal"}
          </p>
          <p className="text-xs text-text-muted">Sign in to view your dashboard</p>
        </div>

        <label className="block text-sm">
          <span className="text-text-muted text-xs">Email</span>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm outline-none focus-visible:border-accent-royal focus-visible:ring-2 focus-visible:ring-accent-cyan"
            required
            data-testid="portal-login-email"
          />
        </label>
        <label className="block text-sm">
          <span className="text-text-muted text-xs">Password</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm outline-none focus-visible:border-accent-royal focus-visible:ring-2 focus-visible:ring-accent-cyan"
            required
            data-testid="portal-login-password"
          />
        </label>

        {error && (
          <p
            className="rounded-card border border-status-red/30 bg-status-red/10 px-3 py-2 text-xs text-status-red"
            role="alert"
          >
            {error}
          </p>
        )}

        <Btn type="submit" className="w-full" loading={submitting} data-testid="portal-login-submit">
          Sign in
        </Btn>

        {branding?.supportEmail && (
          <p className="text-[10px] text-center text-text-muted">
            <a href={`mailto:${branding.supportEmail}`} className="hover:text-accent-cyan">
              {branding.supportEmail}
            </a>
          </p>
        )}
      </form>

      {attribution && <p className="mt-6 text-[10px] text-text-muted">{attribution}</p>}
    </main>
  );
}
