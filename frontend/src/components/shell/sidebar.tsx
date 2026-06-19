"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import { useAuth } from "@/contexts/auth-context";
import { cn } from "@/lib/cn";
import { NAV_GROUPS, NAV_PRIMARY, isNavActive } from "@/lib/nav";

const ROLE_LABEL: Record<string, string> = {
  founder: "Founder",
  manager: "Manager",
  member: "Member",
};

const linkClass = (active: boolean) =>
  cn(
    "interactive-subtle relative block rounded-card px-3 py-2 text-sm active:scale-100",
    active ? "font-medium text-text-primary bg-navy-raised/50" : "text-text-secondary"
  );

export function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const reduceMotion = useReducedMotion();

  return (
    <aside
      className="fixed left-0 top-0 z-30 hidden h-screen w-60 flex-col border-r border-border-hairline bg-navy-base/90 backdrop-blur-xl md:flex"
      aria-label="Main navigation"
    >
      <div className="border-b border-border-hairline px-4 py-5">
        <p className="font-heading text-lg font-bold leading-tight text-gradient">
          Novaro AI
        </p>
        <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.2em] text-text-muted">
          Command Center
        </p>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3" aria-label="Modules">
        <ul className="space-y-0.5">
          {NAV_PRIMARY.map(({ href, label }) => {
            const active = isNavActive(pathname, href);
            return (
              <li key={href}>
                <Link href={href} className="relative block">
                  {active && !reduceMotion && (
                    <motion.div
                      layoutId="nav-active"
                      className="absolute inset-0 rounded-card border border-accent-royal/25 bg-accent-royal/15"
                      transition={{ type: "spring", stiffness: 380, damping: 30 }}
                    />
                  )}
                  {active && reduceMotion && (
                    <div className="absolute inset-0 rounded-card border border-accent-royal/25 bg-accent-royal/15" />
                  )}
                  <span className={linkClass(active)}>{label}</span>
                </Link>
              </li>
            );
          })}
        </ul>

        {NAV_GROUPS.map((group) => (
          <div key={group.id} className="mt-5">
            <p
              className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.15em] text-text-muted"
              id={`nav-group-${group.id}`}
            >
              {group.label}
            </p>
            <ul className="space-y-0.5" aria-labelledby={`nav-group-${group.id}`}>
              {group.items.map(({ href, label }) => {
                const active = isNavActive(pathname, href);
                return (
                  <li key={href}>
                    <Link href={href} className={linkClass(active)}>
                      {label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {user && (
        <div className="border-t border-border-hairline p-3">
          <div className="rounded-card-lg border border-border-hairline bg-navy-deep/60 p-3">
            <div className="flex items-center gap-2.5">
              <div
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent-gradient font-heading text-xs font-bold text-navy-deep"
                aria-hidden
              >
                {user.name.charAt(0)}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate font-heading text-sm font-medium text-text-primary">
                  {user.name}
                </p>
                <p className="truncate text-[10px] text-text-muted">{user.email}</p>
              </div>
            </div>
            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="rounded-full bg-accent-royal/20 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-accent-cyan">
                {ROLE_LABEL[user.role] ?? user.role}
              </span>
              <button
                type="button"
                onClick={() => logout()}
                className="text-[10px] text-text-muted transition-colors hover:text-status-red focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan rounded px-1"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
