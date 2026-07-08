"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import { useAuth } from "@/contexts/auth-context";
import { useAgencyBranding } from "@/contexts/agency-branding-context";
import { cn } from "@/lib/cn";
import { NAV_PRIMARY, isNavActive, navGroupsForRole } from "@/lib/nav";
import { NavIcon } from "@/components/shell/nav-icons";
import { useSidebar } from "@/components/shell/sidebar-context";
import { useCommandPalette } from "@/components/shell/command-palette";

const ROLE_LABEL: Record<string, string> = {
  founder: "Founder",
  manager: "Manager",
  member: "Member",
};

const COLLAPSE_KEY = "novaro-nav-collapsed";

const linkClass = (active: boolean, collapsed: boolean) =>
  cn(
    "interactive-subtle relative flex items-center rounded-card text-sm active:scale-100",
    collapsed ? "justify-center px-2 py-2.5" : "gap-2.5 px-3 py-2",
    active
      ? "font-medium text-text-primary"
      : "text-text-secondary hover:bg-navy-deep/30"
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

function NavLink({
  href,
  label,
  icon,
  active,
  collapsed,
  reduceMotion,
}: {
  href: string;
  label: string;
  icon?: string;
  active: boolean;
  collapsed: boolean;
  reduceMotion: boolean;
}) {
  return (
    <Link
      href={href}
      className="relative block"
      title={collapsed ? label : undefined}
      data-testid={`nav-link-${href.replace(/\//g, "-") || "home"}`}
    >
      {active && !reduceMotion && (
        <motion.div
          layoutId="nav-active"
          className="absolute inset-0 rounded-card border border-accent-royal/20 bg-accent-royal/12 shadow-glow-sm"
          transition={{ type: "spring", stiffness: 380, damping: 30 }}
        />
      )}
      {active && reduceMotion && (
        <div className="absolute inset-0 rounded-card border border-accent-royal/20 bg-accent-royal/12 shadow-glow-sm" />
      )}
      <span className={linkClass(active, collapsed)}>
        <NavIcon name={icon} />
        {!collapsed && <span className="truncate">{label}</span>}
      </span>
    </Link>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const branding = useAgencyBranding();
  const reduceMotion = useReducedMotion() ?? false;
  const { collapsed, toggleCollapsed } = useSidebar();
  const { setOpen: setPaletteOpen } = useCommandPalette();
  const [groupCollapsed, setGroupCollapsed] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setGroupCollapsed(loadCollapsed());
  }, []);

  const groups = useMemo(() => navGroupsForRole(user?.role), [user?.role]);

  const toggleGroup = useCallback(
    (id: string) => {
      setGroupCollapsed((prev) => {
        const group = groups.find((g) => g.id === id);
        const currentlyOpen =
          prev[id] !== undefined ? !prev[id] : group?.defaultOpen !== false;
        const next = { ...prev, [id]: currentlyOpen };
        localStorage.setItem(COLLAPSE_KEY, JSON.stringify(next));
        return next;
      });
    },
    [groups]
  );

  const isGroupOpen = (group: (typeof groups)[0]) => {
    if (collapsed) return true;
    if (groupCollapsed[group.id] !== undefined) return !groupCollapsed[group.id];
    return group.defaultOpen !== false;
  };

  const groupHasActive = (group: (typeof groups)[0]) =>
    group.items.some((item) => isNavActive(pathname, item.href));

  const flatItems = useMemo(
    () => [...NAV_PRIMARY, ...groups.flatMap((g) => g.items)],
    [groups]
  );

  return (
    <aside
      className="glass-sidebar fixed left-0 top-0 z-sidebar hidden h-screen w-[var(--sidebar-width)] flex-col transition-[width] duration-200 md:flex"
      aria-label="Main navigation"
      data-collapsed={collapsed ? "true" : "false"}
    >
      <div className="flex items-center justify-between gap-2 border-b border-divider px-3 py-4">
        <div className={cn("flex min-w-0 items-center gap-2.5", collapsed && "justify-center w-full")}>
          <div className="novaro-mark h-8 w-8 shrink-0" aria-hidden>
            N
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="type-h2 truncate font-bold leading-tight text-gradient">
                {branding.productName}
              </p>
              <p className="type-micro mt-0.5 font-semibold text-text-muted">Command Center</p>
            </div>
          )}
        </div>
        {!collapsed && (
          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="interactive-subtle rounded-card border border-border-hairline p-2 text-text-muted hover:text-accent-cyan"
            aria-label="Global search"
            title="Search (⌘K)"
          >
            <NavIcon name="search" className="opacity-100" />
          </button>
        )}
      </div>

      {!collapsed && (
        <div className="border-b border-divider px-3 py-2">
          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="flex w-full items-center gap-2 rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-left text-sm text-text-muted hover:border-accent-royal/30 hover:text-text-secondary"
            data-testid="sidebar-global-search"
          >
            <NavIcon name="search" />
            <span className="flex-1">Search everything…</span>
            <kbd className="type-micro normal-case tracking-normal">⌘K</kbd>
          </button>
        </div>
      )}

      <nav className="flex-1 overflow-y-auto px-2 py-3" aria-label="Modules">
        {collapsed ? (
          <ul className="space-y-0.5">
            {flatItems.map(({ href, label, icon }) => (
              <li key={href}>
                <NavLink
                  href={href}
                  label={label}
                  icon={icon}
                  active={isNavActive(pathname, href)}
                  collapsed
                  reduceMotion={reduceMotion}
                />
              </li>
            ))}
          </ul>
        ) : (
          <>
            <ul className="space-y-0.5">
              {NAV_PRIMARY.map((item) => (
                <li key={item.href}>
                  <NavLink
                    href={item.href}
                    label={item.label}
                    icon={item.icon}
                    active={isNavActive(pathname, item.href)}
                    collapsed={false}
                    reduceMotion={reduceMotion}
                  />
                </li>
              ))}
            </ul>

            {groups.map((group) => {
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
                      className={cn(
                        "h-3.5 w-3.5 transition-transform motion-reduce:transition-none",
                        open && "rotate-180"
                      )}
                    />
                  </button>
                  {open && (
                    <ul
                      id={`nav-group-${group.id}`}
                      className="space-y-0.5"
                      aria-labelledby={`nav-group-label-${group.id}`}
                    >
                      {group.items.map((item) => (
                        <li key={item.href}>
                          <NavLink
                            href={item.href}
                            label={item.label}
                            icon={item.icon}
                            active={isNavActive(pathname, item.href)}
                            collapsed={false}
                            reduceMotion={reduceMotion}
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              );
            })}
          </>
        )}
      </nav>

      <div className="border-t border-border-hairline p-2">
        <button
          type="button"
          onClick={toggleCollapsed}
          className={cn(
            "interactive-subtle flex w-full items-center rounded-card border border-border-hairline px-3 py-2 text-xs text-text-muted hover:text-text-secondary",
            collapsed && "justify-center px-2"
          )}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          data-testid="sidebar-collapse-toggle"
        >
          <NavIcon name="chevron" className={cn("opacity-100", collapsed ? "rotate-90" : "-rotate-90")} />
          {!collapsed && <span className="ml-2">Collapse sidebar</span>}
        </button>
      </div>

      {user && !collapsed && (
        <div className="border-t border-border-hairline p-3">
          <div className="rounded-card-lg border border-border-hairline bg-navy-deep/70 p-3 shadow-1">
            <div className="flex items-center gap-2.5">
              <div
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent-gradient font-heading text-xs font-bold text-navy-deep"
                aria-hidden
              >
                {user.name.charAt(0)}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate font-heading text-sm font-medium text-text-primary">{user.name}</p>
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
