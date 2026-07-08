"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/contexts/auth-context";
import { usePortalBranding } from "@/contexts/portal-branding-context";
import { vendorAttribution } from "@/lib/public-branding";
import { cn } from "@/lib/cn";

const NAV = [
  { href: "/portal", label: "Home", feature: "dashboards" as const, icon: "⌂" },
  { href: "/portal/reports", label: "Reports", feature: "reports" as const, icon: "📊" },
  { href: "/portal/approvals", label: "Approve", feature: "approvals" as const, icon: "✓" },
  { href: "/portal/invoices", label: "Invoices", feature: "invoices" as const, icon: "₹" },
  { href: "/portal/messages", label: "Messages", feature: "messaging" as const, icon: "💬" },
];

export function PortalShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const branding = usePortalBranding();
  const accent = branding?.primaryColor || branding?.accentColor || "var(--portal-accent, #2a6bff)";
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

  const navItems = NAV.filter((item) => branding?.features?.[item.feature] !== false);

  return (
    <div className="min-h-screen bg-navy-deep pb-20 sm:pb-0" data-testid="portal-shell">
      <header
        className="border-b border-border-hairline bg-navy-base/90 backdrop-blur-xl sticky top-0 z-40"
        style={{ borderBottomColor: `${accent}33` }}
      >
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6 sm:py-4">
          <div className="flex items-center gap-3 min-w-0">
            {branding?.logoUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={branding.logoUrl}
                alt=""
                className="h-9 w-9 rounded-card object-cover shrink-0"
              />
            ) : (
              <div
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-card font-heading text-sm font-bold text-navy-deep"
                style={{ background: accent }}
                aria-hidden
              >
                {(branding?.brandName || "C").charAt(0)}
              </div>
            )}
            <div className="min-w-0">
              <p className="font-heading font-semibold truncate text-sm sm:text-base">
                {branding?.brandName || "Client Portal"}
              </p>
              {attribution && (
                <p className="text-[10px] text-text-muted truncate hidden sm:block">{attribution}</p>
              )}
            </div>
          </div>
          {user && (
            <div className="flex items-center gap-3 shrink-0">
              <span className="hidden sm:block text-xs text-text-muted truncate max-w-[140px]">
                {user.name}
              </span>
              <button
                type="button"
                onClick={() => logout()}
                className="text-xs text-text-muted hover:text-status-red px-2 py-1 rounded-card hover:bg-navy-deep/50"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>

      <nav
        className="hidden sm:block border-b border-border-hairline bg-navy-base/50 overflow-x-auto"
        aria-label="Portal sections"
      >
        <div className="mx-auto flex max-w-6xl gap-1 px-4 sm:px-6">
          {navItems.map(({ href, label }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "whitespace-nowrap px-3 py-3 text-sm border-b-2 transition-colors",
                  active
                    ? "border-current font-medium"
                    : "border-transparent text-text-secondary hover:text-text-primary"
                )}
                style={active ? { color: accent, borderColor: accent } : undefined}
              >
                {label}
              </Link>
            );
          })}
        </div>
      </nav>

      <main id="main-content" className="mx-auto max-w-6xl p-4 sm:p-6 lg:p-8">
        {children}
      </main>

      <nav
        className="fixed bottom-0 inset-x-0 z-50 border-t border-border-hairline bg-navy-base/95 backdrop-blur-xl sm:hidden"
        aria-label="Portal navigation"
        data-testid="portal-mobile-nav"
      >
        <div className="flex justify-around py-2">
          {navItems.map(({ href, label, icon }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "flex flex-col items-center gap-0.5 px-2 py-1 text-[10px] min-w-[56px]",
                  active ? "font-medium" : "text-text-muted"
                )}
                style={active ? { color: accent } : undefined}
              >
                <span className="text-base leading-none" aria-hidden>
                  {icon}
                </span>
                {label}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
