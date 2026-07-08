"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useClient } from "@/contexts/client-context";
import { Tooltip } from "@/components/ui/tooltip";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";
import { NavIcon } from "./nav-icons";

type CreateAction = {
  id: string;
  label: string;
  description: string;
  href: string;
  icon: string;
  shortcut?: string;
};

const ACTIONS: CreateAction[] = [
  {
    id: "contact",
    label: "New contact",
    description: "Add to CRM",
    href: "/contacts?create=contact",
    icon: "contacts",
    shortcut: "C",
  },
  {
    id: "deal",
    label: "New deal",
    description: "Pipeline opportunity",
    href: "/deals?create=deal",
    icon: "deals",
    shortcut: "D",
  },
  {
    id: "content",
    label: "New post",
    description: "Content calendar",
    href: "/content?create=content",
    icon: "content",
    shortcut: "P",
  },
  {
    id: "strategist",
    label: "Ask AI",
    description: "Open Strategist chat",
    href: "/strategist",
    icon: "strategist",
  },
];

export function QuickCreateMenu({ className }: { className?: string }) {
  const router = useRouter();
  const { clientId } = useClient();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  const run = useCallback(
    (action: CreateAction) => {
      setOpen(false);
      if (!clientId && action.id !== "strategist") {
        router.push("/clients");
        return;
      }
      router.push(action.href);
    },
    [clientId, router]
  );

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    if (open) document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  useEffect(() => {
    function onQuickCreate() {
      setOpen(true);
    }
    window.addEventListener("novaro:quick-create", onQuickCreate);
    return () => window.removeEventListener("novaro:quick-create", onQuickCreate);
  }, []);

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      const k = e.key.toLowerCase();
      if (k === "escape") setOpen(false);
      if (k === "c") run(ACTIONS[0]);
      if (k === "d") run(ACTIONS[1]);
      if (k === "p") run(ACTIONS[2]);
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, run]);

  return (
    <div ref={rootRef} className={cn("relative", className)}>
      <Tooltip content="Add contact, deal, or content — or press ⇧N">
        <Btn
          variant="primary"
          className="min-h-[44px] gap-1.5 px-3 text-xs sm:px-4 sm:text-sm"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          aria-haspopup="menu"
          data-testid="quick-create-btn"
        >
          <span className="text-base leading-none" aria-hidden>
            +
          </span>
          Create
          <kbd className="ml-1 hidden rounded-sm border border-navy-deep/30 bg-navy-deep/20 px-1 py-0.5 type-micro normal-case tracking-normal lg:inline">
            ⇧N
          </kbd>
        </Btn>
      </Tooltip>

      {open && (
        <div
          role="menu"
          className="absolute right-0 top-[calc(100%+0.5rem)] z-50 w-64 rounded-card-lg border border-border-hairline bg-navy-base py-1 shadow-3"
          data-testid="quick-create-menu"
        >
          <p className="px-3 py-2 type-micro text-text-muted">Quick create</p>
          {ACTIONS.map((action) => (
            <button
              key={action.id}
              type="button"
              role="menuitem"
              className="flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-navy-raised/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent-cyan"
              onClick={() => run(action)}
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-card bg-accent-royal/12 text-accent-cyan">
                <NavIcon name={action.icon} className="opacity-100" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block type-body font-medium text-text-primary">{action.label}</span>
                <span className="block type-caption text-text-muted">{action.description}</span>
              </span>
              {action.shortcut && (
                <kbd className="type-micro normal-case tracking-normal text-text-disabled">{action.shortcut}</kbd>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
