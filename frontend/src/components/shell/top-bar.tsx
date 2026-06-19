"use client";

import Link from "next/link";
import { Btn } from "@/components/ui/btn";
import { ClientSwitcher } from "./client-switcher";
import { NotificationsBell } from "./notifications-bell";
import { useCommandPalette } from "./command-palette";

interface TopBarProps {
  title: string;
  subtitle?: string;
}

export function TopBar({ title, subtitle }: TopBarProps) {
  const { setOpen } = useCommandPalette();

  return (
    <header
      className="glass-header sticky top-0 z-sticky flex flex-col gap-3 px-[var(--page-padding-x)] py-4 sm:flex-row sm:items-center sm:justify-between"
      data-testid="app-top-bar"
    >
      <div className="min-w-0">
        <h1 className="type-h1 truncate text-text-primary">{title}</h1>
        {subtitle && (
          <p className="mt-0.5 type-body truncate text-text-muted">{subtitle}</p>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 sm:gap-3">
        <ClientSwitcher />
        <NotificationsBell />
        <div className="relative hidden md:block">
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="interactive-subtle flex w-48 items-center gap-2 rounded-card border border-border-hairline bg-navy-base/50 py-2 pl-9 pr-3 text-left type-body text-text-muted hover:border-accent-royal/50 lg:w-56 active:scale-100"
          >
            <span>Ask AI…</span>
            <kbd className="ml-auto type-micro opacity-60">⌘K</kbd>
          </button>
          <svg
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            aria-hidden
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
            />
          </svg>
        </div>
        <Link href="/strategist">
          <Btn variant="primary" className="whitespace-nowrap">
            Ask AI
          </Btn>
        </Link>
      </div>
    </header>
  );
}
