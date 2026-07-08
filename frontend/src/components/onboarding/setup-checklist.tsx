"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Paginated } from "@/lib/types";
import type { Client } from "@/lib/types";
import {
  getChecklistDone,
  setChecklistStep,
  isChecklistDismissed,
  dismissChecklist,
  type ChecklistStepId,
} from "@/lib/onboarding";
import { SETUP_STEPS } from "@/lib/module-guides";
import { Drawer } from "@/components/ui/drawer";
import { Btn } from "@/components/ui/btn";
import { ProgressIndicator } from "@/components/ui/progress-indicator";
import { cn } from "@/lib/cn";

function progress(done: number, total: number) {
  return total === 0 ? 0 : Math.round((done / total) * 100);
}

export function SetupChecklistButton() {
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState<Partial<Record<ChecklistStepId, boolean>>>({});
  const [dismissed, setDismissed] = useState(true);

  useEffect(() => {
    setDone(getChecklistDone());
    setDismissed(isChecklistDismissed());
  }, [open]);

  const clientsQ = useQuery({
    queryKey: ["clients", "checklist"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Client>>("/clients", {
        params: { pageSize: 1 },
      });
      return data;
    },
    staleTime: 60_000,
  });

  useEffect(() => {
    if ((clientsQ.data?.total ?? 0) > 0) {
      setChecklistStep("client", true);
      setDone((d) => ({ ...d, client: true }));
    }
  }, [clientsQ.data?.total]);

  const completedCount = SETUP_STEPS.filter((s) => done[s.id]).length;
  const pct = progress(completedCount, SETUP_STEPS.length);
  const allDone = completedCount >= SETUP_STEPS.length;

  if (dismissed && allDone) return null;

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={cn(
          "interactive-subtle flex min-h-[44px] items-center gap-2 rounded-card border px-2.5 sm:px-3",
          allDone
            ? "border-status-green/30 bg-status-green/10 text-status-green"
            : "border-accent-royal/30 bg-accent-royal/10 text-accent-cyan"
        )}
        data-testid="setup-checklist-btn"
        aria-label={`Setup checklist, ${completedCount} of ${SETUP_STEPS.length} complete`}
      >
        <span className="text-sm" aria-hidden>
          {allDone ? "✓" : "◎"}
        </span>
        <span className="hidden type-caption sm:inline">
          Setup {completedCount}/{SETUP_STEPS.length}
        </span>
        {!allDone && (
          <ProgressIndicator value={pct} showPercent={false} size="sm" className="hidden w-12 lg:block" />
        )}
      </button>

      <Drawer
        open={open}
        onClose={() => setOpen(false)}
        title="Setup checklist"
        subtitle="Finish these steps to get the most from Novaro"
      >
        <ProgressIndicator
          value={pct}
          label={`Setup progress · ${completedCount}/${SETUP_STEPS.length}`}
          className="mb-4"
        />
        <div className="space-y-3" data-testid="setup-checklist">
          {SETUP_STEPS.map((step) => {
            const checked = !!done[step.id];
            return (
              <div
                key={step.id}
                className={cn(
                  "flex items-start gap-3 rounded-card border p-3 transition-colors",
                  checked
                    ? "border-status-green/25 bg-status-green/5"
                    : "border-border-hairline bg-navy-base/30"
                )}
              >
                <input
                  type="checkbox"
                  id={`setup-${step.id}`}
                  checked={checked}
                  onChange={(e) => {
                    setChecklistStep(step.id, e.target.checked);
                    setDone((d) => ({ ...d, [step.id]: e.target.checked }));
                  }}
                  className="mt-1 rounded border-border-hairline"
                />
                <div className="min-w-0 flex-1">
                  <label
                    htmlFor={`setup-${step.id}`}
                    className={cn(
                      "type-label cursor-pointer",
                      checked && "text-text-muted line-through"
                    )}
                  >
                    {step.label}
                  </label>
                  <p className="mt-0.5 type-caption text-text-muted">{step.description}</p>
                  {!checked && (
                    <Link
                      href={step.href}
                      onClick={() => setOpen(false)}
                      className="mt-2 inline-block type-caption font-medium text-accent-cyan hover:underline"
                    >
                      Go →
                    </Link>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <div className="mt-6 flex flex-wrap gap-2 border-t border-divider pt-4">
          <Btn variant="ghost" size="sm" onClick={() => setOpen(false)}>
            Close
          </Btn>
          {allDone && (
            <Btn
              variant="primary"
              size="sm"
              onClick={() => {
                dismissChecklist();
                setDismissed(true);
                setOpen(false);
              }}
            >
              Dismiss checklist
            </Btn>
          )}
        </div>
      </Drawer>
    </>
  );
}
