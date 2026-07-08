"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

export function InstallPrompt() {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null);
  const [dismissed, setDismissed] = useState(false);
  const [installed, setInstalled] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.matchMedia("(display-mode: standalone)").matches) {
      setInstalled(true);
      return;
    }
    const dismissedAt = localStorage.getItem("novaro-pwa-dismiss");
    if (dismissedAt && Date.now() - Number(dismissedAt) < 7 * 86400000) setDismissed(true);

    const onInstall = (e: Event) => {
      e.preventDefault();
      setDeferred(e as BeforeInstallPromptEvent);
    };
    window.addEventListener("beforeinstallprompt", onInstall);
    return () => window.removeEventListener("beforeinstallprompt", onInstall);
  }, []);

  if (installed || dismissed || !deferred) return null;

  return (
    <div
      className="fixed bottom-[calc(4.5rem+env(safe-area-inset-bottom))] left-3 right-3 z-40 md:bottom-4 md:left-auto md:right-4 md:max-w-sm"
      data-testid="pwa-install-prompt"
    >
      <div className="rounded-card-lg border border-accent-cyan/30 bg-navy-base/95 p-4 shadow-glow-sm backdrop-blur-xl">
        <p className="text-sm font-medium text-text-primary">Install Novaro AI</p>
        <p className="mt-1 text-xs text-text-muted">Add to your home screen for fast approvals and offline access.</p>
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            className={cn(
              "flex-1 rounded-card bg-accent-cyan px-3 py-2.5 text-xs font-medium text-navy-deep",
              "min-h-[44px] active:scale-[0.98]"
            )}
            onClick={async () => {
              await deferred.prompt();
              const { outcome } = await deferred.userChoice;
              if (outcome === "accepted") setInstalled(true);
              setDeferred(null);
            }}
          >
            Install
          </button>
          <button
            type="button"
            className="rounded-card px-3 py-2.5 text-xs text-text-muted min-h-[44px]"
            onClick={() => {
              localStorage.setItem("novaro-pwa-dismiss", String(Date.now()));
              setDismissed(true);
            }}
          >
            Not now
          </button>
        </div>
      </div>
    </div>
  );
}
