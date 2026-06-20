"use client";

import { FormEvent, useState } from "react";
import { useAuth } from "@/contexts/auth-context";
import { useAgencyBranding } from "@/contexts/agency-branding-context";
import { Btn } from "@/components/ui/btn";
import { vendorAttribution } from "@/lib/public-branding";

export default function LoginPage() {
  const { login, loading, user } = useAuth();
  const branding = useAgencyBranding();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) {
    if (typeof window !== "undefined") window.location.href = "/";
    return null;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
    } catch {
      setError("Invalid email or password");
    } finally {
      setSubmitting(false);
    }
  }

  const logo = branding.logoDarkUrl || branding.logoLightUrl;
  const attribution = vendorAttribution({
    brandName: branding.productName,
    logoUrl: logo,
    primaryColor: branding.primaryColor,
    accentColor: branding.accentColor,
    productName: branding.productName,
    hideVendorBranding: branding.hideVendorBranding,
    supportEmail: branding.supportEmail,
  });

  return (
    <main
      id="main-content"
      className="flex min-h-screen flex-col items-center justify-center bg-navy-deep p-6"
      data-testid="login-page"
    >
      <div className="glass-card w-full max-w-md p-8 shadow-glow">
        <div className="flex flex-col items-center text-center">
          {logo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={logo}
              alt=""
              className="h-12 max-w-[200px] object-contain"
            />
          ) : (
            <h1 className="font-heading text-2xl font-bold text-gradient">
              {branding.productName}
            </h1>
          )}
          <p className="mt-2 text-sm text-text-secondary">
            Sign in to your marketing workspace
          </p>
        </div>

        {loading ? (
          <div className="mt-10 flex justify-center" role="status" aria-label="Loading">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-accent-cyan border-t-transparent" />
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-8 space-y-4" data-testid="login-form">
            <div>
              <label htmlFor="email" className="mb-1 block text-xs font-medium text-text-muted">
                Email
              </label>
              <input
                id="email"
                data-testid="login-email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm text-text-primary outline-none focus-visible:border-accent-royal focus-visible:ring-2 focus-visible:ring-accent-cyan"
                placeholder="you@youragency.com"
              />
            </div>
            <div>
              <label htmlFor="password" className="mb-1 block text-xs font-medium text-text-muted">
                Password
              </label>
              <input
                id="password"
                data-testid="login-password"
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm text-text-primary outline-none focus-visible:border-accent-royal focus-visible:ring-2 focus-visible:ring-accent-cyan"
                placeholder="••••••••"
              />
            </div>

            {error && (
              <p className="rounded-card border border-status-red/30 bg-status-red/10 px-3 py-2 text-sm text-status-red" role="alert">
                {error}
              </p>
            )}

            <Btn type="submit" className="w-full" loading={submitting} data-testid="login-submit">
              Sign in
            </Btn>
          </form>
        )}

        {branding.supportEmail && (
          <p className="mt-6 text-center text-xs text-text-muted">
            Need help?{" "}
            <a
              href={`mailto:${branding.supportEmail}`}
              className="text-accent-cyan hover:underline"
            >
              {branding.supportEmail}
            </a>
          </p>
        )}
      </div>

      {attribution && (
        <p className="mt-6 text-[10px] text-text-muted">{attribution}</p>
      )}
    </main>
  );
}
