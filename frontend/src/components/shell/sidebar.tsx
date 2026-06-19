"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/contexts/auth-context";
import { useAgencyBranding } from "@/contexts/agency-branding-context";
import { cn } from "@/lib/cn";
import { NAV_PRIMARY, isNavActive, navGroupsForRole } from "@/lib/nav";
import { NavIcon } from "@/components/shell/nav-icons";

const ROLE_LABEL: Record<string, string> = {
  founder: "Founder",
  manager: "Manager",
  member: "Member",
};

const COLLAPSE_KEY = "novaro-nav-collapsed";

const linkClass = (active: boolean) =>
  cn(
    "interactive-subtle relative flex items-center gap-2.5 rounded-card px-3 py-2 text-sm active:scale-100",
    active ? "font-medium text-text-primary bg-navy-raised/50" : "text-text-secondary"
  );

function loadCollapsed(): Record<string, boolean> {
  if (typeof window === "undefined") return {};
  try {
    const raw = localStorage.getItem(COLLAPSE_KEY);
    return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

export function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const branding = useAgencyBranding();
  const reduceMotion = useReducedMotion();
  const [search, setSearch] = useState("");
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setCollapsed(loadCollapsed());
  }, []);

  const toggleGroup = useCallback((id: string) => {
    setCollapsed((prev) => {
      const next = { ...prev, [id]: !prev[id] };
      localStorage.setItem(COLLAPSE_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const groups = useMemo(() => navGroupsForRole(user?.role), [user?.role]);

  const q = search.trim().toLowerCase();
  const filteredPrimary = useMemo(
    () => (q ? NAV_PRIMARY.filter((i) => i.label.toLowerCase().includes(q)) : NAV_PRIMARY),
    [q]
  );
  const filteredGroups = useMemo(() => {
    if (!q) return groups;
    return groups
      .map((g) => ({
        ...g,
        items: g.items.filter(
          (i) =>
            i.label.toLowerCase().includes(q) || i.href.toLowerCase().includes(q.replace(/\s+/g, ""))
        ),
      }))
      .filter((g) => g.items.length > 0);
  }, [groups, q]);

  const isGroupOpen = (group: (typeof groups)[0]) => {
    if (q) return true;
    if (collapsed[group.id] !== undefined) return !collapsed[group.id];
    return group.defaultOpen !== false;
  };

  const groupHasActive = (group: (typeof groups)[0]) =>
    group.items.some((item) => isNavActive(pathname, item.href));

  return (
    <aside
      className="fixed left-0 top-0 z-30 hidden h-screen w-60 flex-col border-r border-border-hairline bg-navy-base/90 backdrop-blur-xl md:flex"
      aria-label="Main navigation"
    >
      <div className="border-b border-border-hairline px-4 py-5">
        <p className="font-heading text-lg font-bold leading-tight text-gradient">
          {branding.productName}
        </p>
        <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.2em] text-text-muted">
          Command Center
        </p>
      </div>

      <div className="border-b border-border-hairline px-3 py-2">
        <label className="relative block">
          <span className="sr-only">Search modules</span>
          <NavIcon
            name="search"
            className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-text-muted"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search modules…"
            className="w-full rounded-card border border-border-hairline bg-navy-deep/50 py-2 pl-8 pr-3 text-sm text-text-primary placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
            data-testid="sidebar-search"
          />
        </label>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3" aria-label="Modules">
        {filteredPrimary.length > 0 && (
          <ul className="space-y-0.5">
            {filteredPrimary.map(({ href, label, icon }) => {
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
                    <span className={linkClass(active)}>
                      <NavIcon name={icon} />
                      {label}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}

        {filteredGroups.map((group) => {
          const open = isGroupOpen(group);
          const activeInGroup = groupHasActive(group);
          return (
            <div key={group.id} className="mt-4">
              <button
                type="button"
                className={cn(
                  "mb-1 flex w-full items-center justify-between rounded-card px-3 py-1.5 text-left text-[10px] font-semibold uppercase tracking-[0.15em] transition-colors hover:bg-navy-deep/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan",
                  activeInGroup ? "text-accent-cyan" : "text-text-muted"
                )}
                aria-expanded={open}
                aria-controls={`nav-group-${group.id}`}
                onClick={() => toggleGroup(group.id)}
                data-testid={`nav-group-toggle-${group.id}`}
              >
                <span id={`nav-group-label-${group.id}`}>{group.label}</span>
                <NavIcon
                  name="chevron"
                  className={cn("h-3.5 w-3.5 transition-transform motion-reduce:transition-none", open && "rotate-180")}
                />
              </button>
              {open && (
                <ul
                  id={`nav-group-${group.id}`}
                  className="space-y-0.5"
                  aria-labelledby={`nav-group-label-${group.id}`}
                >
                  {group.items.map(({ href, label, icon }) => {
                    const active = isNavActive(pathname, href);
                    return (
                      <li key={href}>
                        <Link href={href} className={linkClass(active)} data-testid={`nav-link-${href.replace(/\//g, "-") || "home"}`}>
                          <NavIcon name={icon} />
                          {label}
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          );
        })}

        {q && filteredPrimary.length === 0 && filteredGroups.length === 0 && (
          <p className="px-3 py-4 text-sm text-text-muted">No modules match &ldquo;{search}&rdquo;</p>
        )}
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
                className="rounded px-1 text-[10px] text-text-muted transition-colors hover:text-status-red focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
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
