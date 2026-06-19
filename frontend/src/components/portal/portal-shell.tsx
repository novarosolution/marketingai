"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/contexts/auth-context";
import { usePortalBranding } from "@/contexts/portal-branding-context";
import { cn } from "@/lib/cn";

const NAV = [
  { href: "/portal", label: "Dashboard", feature: "dashboards" as const },
  { href: "/portal/reports", label: "Reports", feature: "reports" as const },
  { href: "/portal/approvals", label: "Approvals", feature: "approvals" as const },
  { href: "/portal/invoices", label: "Invoices", feature: "invoices" as const },
  { href: "/portal/messages", label: "Messages", feature: "messaging" as const },
];

export function PortalShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const branding = usePortalBranding();
  const accent = branding?.accentColor || "var(--portal-accent, #2a6bff)";

  const navItems = NAV.filter(
    (item) => branding?.features?.[item.feature] !== false
  );

  return (
    <div className="min-h-screen bg-navy-deep">
      <header
        className="border-b border-border-hairline bg-navy-base/90 backdrop-blur-xl"
        style={{ borderBottomColor: `${accent}33` }}
      >
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            {branding?.logoUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={branding.logoUrl}
                alt=""
                className="h-9 w-9 rounded-card object-cover"
              />
            ) : (
              <div
                className="flex h-9 w-9 items-center justify-center rounded-card font-heading text-sm font-bold text-navy-deep"
                style={{ background: accent }}
              >
                {(branding?.brandName || "C").charAt(0)}
              </div>
            )}
            <div className="min-w-0">
              <p className="font-heading font-semibold truncate">
                {branding?.brandName || "Client Portal"}
              </p>
              <p className="text-[10px] text-text-muted uppercase tracking-wider">
                Powered by Novaro
              </p>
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
                className="text-xs text-text-muted hover:text-status-red"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>

      <nav className="border-b border-border-hairline bg-navy-base/50 overflow-x-auto">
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

      <main className="mx-auto max-w-6xl p-4 sm:p-6 lg:p-8">{children}</main>
    </div>
  );
}
