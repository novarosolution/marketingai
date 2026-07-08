"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "@/contexts/auth-context";
import { cn } from "@/lib/cn";
import { NAV_PRIMARY, isNavActive, navGroupsForRole } from "@/lib/nav";
import { NavIcon } from "@/components/shell/nav-icons";

const linkClass = (active: boolean) =>
  cn(
    "flex min-h-[44px] items-center gap-3 rounded-card px-3 py-2.5 text-sm",
    active ? "bg-navy-raised/60 font-medium text-text-primary" : "text-text-secondary"
  );

export function MobileMenu({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [search, setSearch] = useState("");
  const groups = useMemo(() => navGroupsForRole(user?.role), [user?.role]);
  const q = search.trim().toLowerCase();

  useEffect(() => {
    if (!open) return;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKey);
    };
  }, [open, onClose]);

  const filteredGroups = useMemo(() => {
    if (!q) return groups;
    return groups
      .map((g) => ({
        ...g,
        items: g.items.filter((i) => i.label.toLowerCase().includes(q) || i.href.includes(q)),
      }))
      .filter((g) => g.items.length > 0);
  }, [groups, q]);

  const filteredPrimary = q
    ? NAV_PRIMARY.filter((i) => i.label.toLowerCase().includes(q))
    : NAV_PRIMARY;

  const handleNav = useCallback(() => onClose(), [onClose]);

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            className="fixed inset-0 z-drawer-backdrop bg-navy-deep/70 backdrop-blur-sm md:hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            aria-hidden
          />
          <motion.aside
            className="fixed inset-y-0 left-0 z-drawer flex w-[min(85vw,18rem)] flex-col border-r border-border-hairline bg-navy-base/98 backdrop-blur-xl md:hidden"
            initial={{ x: "-100%" }}
            animate={{ x: 0 }}
            exit={{ x: "-100%" }}
            transition={{ type: "spring", damping: 28, stiffness: 320 }}
            data-testid="mobile-menu"
            aria-label="Navigation menu"
          >
            <div className="flex items-center justify-between border-b border-border-hairline px-4 py-3 pt-[calc(0.75rem+env(safe-area-inset-top))]">
              <span className="type-label text-text-primary">Menu</span>
              <button type="button" onClick={onClose} className="min-h-[44px] min-w-[44px] rounded-card p-2 text-text-muted" aria-label="Close menu">
                ✕
              </button>
            </div>
            <div className="px-3 py-2">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search modules…"
                className="w-full rounded-card border border-border-hairline bg-navy-deep/50 px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
              />
            </div>
            <nav className="flex-1 overflow-y-auto px-2 pb-4">
              {filteredPrimary.map((item) => (
                <Link key={item.href} href={item.href} onClick={handleNav} className={linkClass(isNavActive(pathname, item.href))}>
                  {item.icon && <NavIcon name={item.icon} />}
                  {item.label}
                </Link>
              ))}
              {filteredGroups.map((group) => (
                <div key={group.id} className="mt-3">
                  <p className="px-3 py-1 text-[10px] uppercase tracking-wide text-text-muted">{group.label}</p>
                  {group.items.map((item) => (
                    <Link key={item.href} href={item.href} onClick={handleNav} className={linkClass(isNavActive(pathname, item.href))}>
                      {item.icon && <NavIcon name={item.icon} />}
                      {item.label}
                    </Link>
                  ))}
                </div>
              ))}
            </nav>
            <div className="border-t border-border-hairline p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))]">
              <p className="px-3 text-xs text-text-muted truncate">{user?.name}</p>
              <button type="button" onClick={() => { logout(); onClose(); }} className="mt-1 w-full rounded-card px-3 py-2.5 text-left text-sm text-text-secondary min-h-[44px]">
                Sign out
              </button>
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
