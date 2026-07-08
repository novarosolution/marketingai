"use client";

import { Panel } from "@/components/ui/panel";
import { cn } from "@/lib/cn";
import { useTheme } from "@/contexts/theme-context";
import { useAgencyBranding } from "@/contexts/agency-branding-context";
import { useAuth } from "@/contexts/auth-context";
import type { ThemeMode } from "@/lib/theme";
import Link from "next/link";

const MODES: { id: ThemeMode; label: string; description: string }[] = [
  { id: "light", label: "Light", description: "Bright surfaces, high contrast text" },
  { id: "dark", label: "Dark", description: "Default command-center look" },
  { id: "system", label: "System", description: "Match your device preference" },
];

export function AppearanceSettingsPanel() {
  const { mode, setMode, resolved } = useTheme();
  const branding = useAgencyBranding();
  const { user } = useAuth();
  const isFounder = user?.role === "founder";

  return (
    <div className="space-y-6" data-testid="appearance-settings">
      <Panel title="Theme" subtitle="Light and dark modes share the same design tokens">
        <div className="grid gap-3 sm:grid-cols-3">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              data-testid={`theme-mode-${m.id}`}
              className={cn(
                "rounded-card border p-4 text-left transition-colors",
                mode === m.id
                  ? "border-accent-cyan/50 bg-accent-royal/10 ring-1 ring-accent-cyan/30"
                  : "border-border-hairline bg-surface-card hover:border-accent-royal/25"
              )}
            >
              <div
                className={cn(
                  "mb-3 h-16 rounded-card border border-border-hairline",
                  m.id === "light" && "bg-[#f4f6fa]",
                  m.id === "dark" && "bg-[#0a1222]",
                  m.id === "system" &&
                    "bg-gradient-to-r from-[#f4f6fa] to-[#0a1222]"
                )}
                aria-hidden
              />
              <p className="type-body font-medium text-text-primary">{m.label}</p>
              <p className="mt-1 type-caption text-text-muted">{m.description}</p>
            </button>
          ))}
        </div>
        <p className="mt-3 type-caption text-text-muted">
          Active theme: <strong className="text-text-secondary">{resolved}</strong>
          {mode === "system" && " (from system)"}
        </p>
      </Panel>

      <Panel
        title="Agency accent"
        subtitle="Primary and accent colors flow through buttons, charts, links, and glows"
      >
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-3">
            <span
              className="h-12 w-12 rounded-card border border-border-hairline shadow-glow-sm"
              style={{ background: branding.primaryColor }}
              aria-hidden
            />
            <div>
              <p className="type-caption text-text-muted">Primary</p>
              <p className="font-mono text-sm text-text-primary">{branding.primaryColor}</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span
              className="h-12 w-12 rounded-card border border-border-hairline"
              style={{ background: branding.accentColor }}
              aria-hidden
            />
            <div>
              <p className="type-caption text-text-muted">Accent</p>
              <p className="font-mono text-sm text-text-primary">{branding.accentColor}</p>
            </div>
          </div>
          <div
            className="h-12 min-w-[120px] flex-1 rounded-card"
            style={{
              background: `linear-gradient(135deg, ${branding.accentColor}, ${branding.primaryColor})`,
            }}
            aria-hidden
          />
        </div>
        {isFounder ? (
          <p className="mt-4 type-caption text-text-muted">
            Edit colors in{" "}
            <Link href="/settings?tab=branding" className="text-accent-cyan hover:underline">
              Branding
            </Link>
            . Changes apply across dashboard, portal, and charts instantly.
          </p>
        ) : (
          <p className="mt-4 type-caption text-text-muted">
            Accent colors are set by your agency founder in Branding settings.
          </p>
        )}
      </Panel>

      <Panel title="Preview" subtitle="Sample surfaces in the current theme">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="glass-card p-4">
            <p className="type-label">Glass card</p>
            <p className="mt-2 type-body text-text-primary">Primary text on card surface</p>
            <p className="type-caption text-text-muted">Muted supporting copy</p>
            <button
              type="button"
              className="mt-3 rounded-card bg-accent-gradient px-3 py-2 text-sm font-medium text-[var(--accent-on-gradient)]"
            >
              Primary action
            </button>
          </div>
          <div className="surface-raised p-4">
            <p className="type-label">Data table row</p>
            <table className="mt-2 w-full text-sm">
              <thead>
                <tr className="border-b border-divider text-left type-caption text-text-muted">
                  <th className="pb-2">Metric</th>
                  <th className="pb-2 text-right">Value</th>
                </tr>
              </thead>
              <tbody>
                <tr className="border-b border-divider">
                  <td className="py-2 text-text-primary">Revenue</td>
                  <td className="py-2 text-right text-status-green">₹4.2L</td>
                </tr>
                <tr>
                  <td className="py-2 text-text-primary">Spend</td>
                  <td className="py-2 text-right text-text-secondary">₹1.1L</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </Panel>
    </div>
  );
}
