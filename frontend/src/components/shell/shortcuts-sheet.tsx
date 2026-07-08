"use client";

import { cn } from "@/lib/cn";

type ShortcutRow = { keys: string[]; label: string };

const SECTIONS: { title: string; rows: ShortcutRow[] }[] = [
  {
    title: "Global",
    rows: [
      { keys: ["⌘", "K"], label: "Command palette — search, navigate, ask AI" },
      { keys: ["⌘", "⇧", "N"], label: "Quick create menu" },
      { keys: ["⌘", "/"], label: "This shortcuts sheet" },
      { keys: ["?"], label: "Shortcuts help (when not typing)" },
    ],
  },
  {
    title: "Go to",
    rows: [
      { keys: ["g", "d"], label: "Dashboard" },
      { keys: ["g", "c"], label: "CRM / Contacts" },
      { keys: ["g", "p"], label: "Pipeline / Deals" },
      { keys: ["g", "s"], label: "AI Strategist" },
      { keys: ["g", "a"], label: "Approvals" },
    ],
  },
  {
    title: "Quick create",
    rows: [
      { keys: ["Create", "→", "Contact"], label: "New contact (from anywhere)" },
      { keys: ["Create", "→", "Deal"], label: "New deal" },
      { keys: ["Create", "→", "Post"], label: "New content post" },
    ],
  },
];

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex min-w-[1.25rem] items-center justify-center rounded-sm border border-border-hairline bg-navy-deep/70 px-1.5 py-0.5 font-body text-[10px] font-medium text-text-secondary">
      {children}
    </kbd>
  );
}

export function ShortcutsSheet({
  open,
  onClose,
  onOpenPalette,
}: {
  open: boolean;
  onClose: () => void;
  onOpenPalette: () => void;
}) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[110] flex items-end justify-center bg-[var(--modal-backdrop)] p-4 backdrop-blur-sm sm:items-center"
      onClick={onClose}
      role="presentation"
    >
      <div
        className="w-full max-w-md rounded-card-lg border border-border-hairline bg-navy-base shadow-3"
        role="dialog"
        aria-modal="true"
        aria-label="Keyboard shortcuts"
        onClick={(e) => e.stopPropagation()}
        data-testid="shortcuts-sheet"
      >
        <div className="flex items-center justify-between border-b border-divider px-5 py-4">
          <div>
            <h2 className="type-h2 text-text-primary">Keyboard shortcuts</h2>
            <p className="mt-0.5 type-caption text-text-muted">Works across the app</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="interactive-subtle rounded-card px-2 py-1 type-caption text-text-muted"
          >
            Esc
          </button>
        </div>

        <div className="max-h-[60vh] space-y-5 overflow-y-auto p-5">
          {SECTIONS.map((section) => (
            <div key={section.title}>
              <p className="type-eyebrow mb-2 text-text-muted">{section.title}</p>
              <ul className="space-y-2">
                {section.rows.map((row) => (
                  <li key={row.label} className="flex items-center justify-between gap-3">
                    <span className="type-caption text-text-secondary">{row.label}</span>
                    <span className="flex shrink-0 items-center gap-1">
                      {row.keys.map((k, i) => (
                        <Kbd key={`${row.label}-${i}`}>{k}</Kbd>
                      ))}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="flex items-center justify-between border-t border-divider px-5 py-3">
          <button
            type="button"
            onClick={onOpenPalette}
            className={cn(
              "type-caption text-accent-cyan interactive-subtle rounded-card px-1 py-0.5"
            )}
          >
            Open command palette
          </button>
          <p className="type-micro text-text-disabled">Press ⌘/ anytime</p>
        </div>
      </div>
    </div>
  );
}
