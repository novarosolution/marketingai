"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/cn";
import { NAV_MOBILE, isNavActive } from "@/lib/nav";
import { useCommandPalette } from "./command-palette";

export function MobileNav() {
  const pathname = usePathname();
  const { setOpen } = useCommandPalette();

  return (
    <nav
      className="fixed bottom-0 left-0 right-0 z-30 flex border-t border-border-hairline bg-navy-base/95 backdrop-blur-xl pb-[env(safe-area-inset-bottom)] md:hidden"
      aria-label="Mobile navigation"
    >
      {NAV_MOBILE.map(({ href, shortLabel, label }) => {
        const active = isNavActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex min-h-[48px] flex-1 flex-col items-center justify-center py-2 text-[10px] font-medium transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent-cyan",
              active ? "text-accent-cyan" : "text-text-muted"
            )}
          >
            <span>{shortLabel ?? label}</span>
          </Link>
        );
      })}
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={cn(
          "flex min-h-[48px] flex-1 flex-col items-center justify-center py-2 text-[10px] font-medium text-text-muted",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent-cyan"
        )}
        aria-label="Open command menu (⌘K)"
      >
        More
      </button>
    </nav>
  );
}
