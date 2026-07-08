"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Btn } from "@/components/ui/btn";
import { ClientSwitcher } from "./client-switcher";
import { NotificationsBell } from "./notifications-bell";
import { QuickCreateMenu } from "./quick-create-menu";
import { useCommandPalette } from "./command-palette";
import { useMobileMenu } from "./mobile-menu-context";
import { useShortcutsHelp } from "./keyboard-shortcuts";
import { NavIcon } from "./nav-icons";
import { useNavHistory } from "@/hooks/use-nav-history";
import { routeContext } from "@/lib/page-context";
import { SetupChecklistButton } from "@/components/onboarding/setup-checklist";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { cn } from "@/lib/cn";

interface TopBarProps {
  title: string;
  subtitle?: string;
}

export function TopBar({ title, subtitle }: TopBarProps) {
  const pathname = usePathname();
  const { setOpen: setPaletteOpen } = useCommandPalette();
  const { openMenu } = useMobileMenu();
  const { openHelp } = useShortcutsHelp();
  const { goBackHref, backLabel } = useNavHistory();
  const { breadcrumbs } = routeContext(pathname);

  return (
    <header
      className="glass-header sticky top-0 z-sticky flex flex-col gap-3 px-[var(--page-padding-x)] py-3 pt-[calc(0.75rem+env(safe-area-inset-top))] sm:flex-row sm:items-center sm:justify-between sm:py-4"
      data-testid="app-top-bar"
    >
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <button
          type="button"
          onClick={openMenu}
          className="interactive-subtle mt-0.5 flex min-h-[44px] min-w-[44px] shrink-0 items-center justify-center rounded-card border border-border-hairline bg-navy-base/50 md:hidden"
          aria-label="Open menu"
          data-testid="mobile-menu-button"
        >
          <NavIcon name="dashboard" className="h-5 w-5 opacity-100" />
        </button>

        <div className="min-w-0 flex-1">
          {goBackHref && (
            <Link
              href={goBackHref}
              className="mb-1 inline-flex items-center gap-1 type-caption text-text-muted transition-colors hover:text-accent-cyan"
              data-testid="nav-back"
            >
              <span aria-hidden>←</span>
              Back to {backLabel}
            </Link>
          )}

          {breadcrumbs && breadcrumbs.length > 1 && (
            <nav aria-label="Breadcrumb" className="mb-1">
              <ol className="flex flex-wrap items-center gap-1 type-caption text-text-muted">
                {breadcrumbs.map((item, i) => (
                  <li key={`${item.label}-${i}`} className="flex items-center gap-1">
                    {i > 0 && <span aria-hidden className="opacity-40">/</span>}
                    {item.href ? (
                      <Link href={item.href} className="hover:text-text-secondary">
                        {item.label}
                      </Link>
                    ) : (
                      <span className="text-text-secondary">{item.label}</span>
                    )}
                  </li>
                ))}
              </ol>
            </nav>
          )}

          <h1 className="type-h1 truncate text-text-primary">{title}</h1>
          {subtitle && (
            <p className="mt-0.5 hidden truncate type-caption text-text-muted sm:block">{subtitle}</p>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
        <SetupChecklistButton />
        <ThemeToggle compact />
        <ClientSwitcher />
        <button
          type="button"
          onClick={() => setPaletteOpen(true)}
          className="interactive-subtle flex min-h-[44px] min-w-[44px] items-center justify-center rounded-card border border-border-hairline bg-navy-base/50 md:hidden"
          aria-label="Open search"
        >
          <NavIcon name="search" className="opacity-100" />
        </button>
        <NotificationsBell />
        <div className="relative hidden md:block">
          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="interactive-subtle flex w-44 items-center gap-2 rounded-card border border-border-hairline bg-navy-base/50 py-2 pl-9 pr-3 text-left type-body text-text-muted hover:border-accent-royal/35 hover:bg-navy-base/80 active:scale-100 lg:w-52"
            aria-label="Open command palette"
          >
            <span>Search…</span>
            <kbd className="ml-auto rounded-sm border border-border-hairline bg-navy-deep/50 px-1.5 py-0.5 type-micro normal-case tracking-normal text-text-disabled">
              ⌘K
            </kbd>
          </button>
          <NavIcon
            name="search"
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-muted"
          />
        </div>
        <Link href="/strategist" className="hidden sm:block">
          <Btn variant="ghost" className="min-h-[44px] whitespace-nowrap px-3 text-xs sm:text-sm">
            Ask AI
          </Btn>
        </Link>
        <QuickCreateMenu />
        <button
          type="button"
          onClick={openHelp}
          className={cn(
            "interactive-subtle hidden min-h-[44px] items-center justify-center rounded-card border border-border-hairline px-2.5 text-text-muted sm:flex",
            "hover:border-accent-royal/30 hover:text-text-secondary"
          )}
          aria-label="Keyboard shortcuts"
          title="Keyboard shortcuts (⌘/)"
        >
          <span className="type-micro normal-case tracking-normal">⌘/</span>
        </button>
      </div>
    </header>
  );
}
