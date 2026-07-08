"use client";

import { useEffect } from "react";
import {
  applyPublicBrandingCss,
  brandLogoUrl,
  type PublicBrandingBundle,
  vendorAttribution,
} from "@/lib/public-branding";
import { cn } from "@/lib/cn";
import { EmptyState } from "@/components/ui/empty-state";

type Props = {
  branding?: PublicBrandingBundle | null;
  title?: string;
  subtitle?: string;
  children: React.ReactNode;
  loading?: boolean;
  error?: string | null;
  testId?: string;
  narrow?: boolean;
  footer?: boolean;
  className?: string;
};

export function PublicPageShell({
  branding,
  title,
  subtitle,
  children,
  loading,
  error,
  testId,
  narrow,
  footer = true,
  className,
}: Props) {
  useEffect(() => {
    applyPublicBrandingCss(branding ?? null);
  }, [branding]);

  const logo = brandLogoUrl(branding ?? null);
  const accent = branding?.primaryColor || branding?.accentColor || "var(--accent-royal)";
  const attribution = vendorAttribution(branding ?? null);

  if (loading) {
    return (
      <div
        className="flex min-h-screen items-center justify-center bg-navy-deep px-4"
        data-testid={testId ? `${testId}-loading` : "public-page-loading"}
      >
        <div
          className="h-10 w-10 animate-spin rounded-full border-2 border-t-transparent"
          style={{ borderColor: `${accent}66`, borderTopColor: "transparent" }}
          role="status"
          aria-label="Loading"
        />
      </div>
    );
  }

  if (error) {
    return (
      <div
        className="flex min-h-screen items-center justify-center bg-navy-deep px-4"
        data-testid={testId ? `${testId}-error` : "public-page-error"}
      >
        <EmptyState
          icon="search"
          title="Page not found"
          description={error}
          className="max-w-md w-full"
        />
      </div>
    );
  }

  return (
    <div
      className={cn("min-h-screen bg-navy-deep text-text-primary", className)}
      data-testid={testId}
    >
      <header className="border-b border-border-hairline/60 bg-navy-base/40 backdrop-blur-md">
        <div
          className={cn(
            "mx-auto flex items-center gap-3 px-4 py-4 sm:px-6",
            narrow ? "max-w-md" : "max-w-4xl"
          )}
        >
          {logo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={logo} alt="" className="h-9 max-w-[140px] object-contain" />
          ) : branding?.brandName ? (
            <div
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-card font-heading text-sm font-bold text-navy-deep"
              style={{ background: accent }}
              aria-hidden
            >
              {branding.brandName.charAt(0)}
            </div>
          ) : null}
          <div className="min-w-0">
            {(title || branding?.brandName) && (
              <p className="font-heading text-sm font-semibold truncate">
                {title || branding?.brandName}
              </p>
            )}
            {subtitle && <p className="text-[11px] text-text-muted truncate">{subtitle}</p>}
          </div>
        </div>
      </header>

      <main
        id="main-content"
        className={cn("mx-auto px-4 py-8 sm:px-6 sm:py-10", narrow ? "max-w-md" : "max-w-4xl")}
      >
        {children}
      </main>

      {footer && (
        <footer className="border-t border-border-hairline/40 py-6 text-center">
          {attribution && (
            <p className="text-[10px] text-text-muted">{attribution}</p>
          )}
          {branding?.supportEmail && (
            <p className="mt-1 text-[10px] text-text-muted">
              <a
                href={`mailto:${branding.supportEmail}`}
                className="hover:text-accent-cyan underline-offset-2 hover:underline"
              >
                {branding.supportEmail}
              </a>
            </p>
          )}
        </footer>
      )}
    </div>
  );
}
