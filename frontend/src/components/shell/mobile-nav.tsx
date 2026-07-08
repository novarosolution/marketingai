"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/cn";
import { NAV_MOBILE, isNavActive } from "@/lib/nav";
import { NavIcon } from "@/components/shell/nav-icons";
import { useMobileMenu } from "./mobile-menu-context";

export function MobileNav() {
  const pathname = usePathname();
  const { openMenu } = useMobileMenu();

  return (
    <nav
      className="fixed bottom-0 left-0 right-0 z-30 flex border-t border-divider bg-navy-base/95 backdrop-blur-xl pb-[env(safe-area-inset-bottom)] md:hidden shadow-2"
      aria-label="Mobile navigation"
      data-testid="mobile-nav"
    >
      {NAV_MOBILE.map(({ href, shortLabel, label, icon }) => {
        const active = isNavActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex min-h-[52px] flex-1 flex-col items-center justify-center gap-0.5 py-1.5 text-[10px] font-medium transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent-cyan",
              active ? "text-accent-cyan" : "text-text-muted hover:text-text-secondary"
            )}
          >
            {icon && <NavIcon name={icon} className={cn("h-5 w-5", active && "opacity-100")} />}
            <span>{shortLabel ?? label}</span>
          </Link>
        );
      })}
      <button
        type="button"
        onClick={openMenu}
        className={cn(
          "flex min-h-[52px] flex-1 flex-col items-center justify-center gap-0.5 py-1.5 text-[10px] font-medium text-text-muted",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent-cyan"
        )}
        aria-label="Open navigation menu"
        data-testid="mobile-nav-more"
      >
        <NavIcon name="dashboard" className="h-5 w-5 rotate-90" />
        More
      </button>
    </nav>
  );
}
