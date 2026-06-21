"use client";

import Link from "next/link";
import { useClient } from "@/contexts/client-context";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { Btn } from "@/components/ui/btn";
import { PageActionsBar } from "@/components/ui/page-shell";
import { ClientSwitcher } from "@/components/shell/client-switcher";
import { cn } from "@/lib/cn";

type Props = {
  /** Kept for compatibility; rendered in app TopBar only. */
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  toolbar?: React.ReactNode;
  testId?: string;
  children: React.ReactNode;
  requireClient?: boolean;
  showClientSwitcher?: boolean;
  className?: string;
  contentClassName?: string;
};

/**
 * Shared wrapper for domain pages. TopBar owns title/subtitle — shell renders actions only.
 */
export function DomainPageShell({
  action,
  toolbar,
  testId,
  children,
  requireClient = true,
  showClientSwitcher = false,
  className,
  contentClassName,
}: Props) {
  const { clientId, loading } = useClient();

  if (requireClient && !loading && !clientId) {
    return (
      <ModuleEmptyState
        preset="no-client"
        action={
          <Link href="/clients">
            <Btn variant="primary">Add a client</Btn>
          </Link>
        }
      />
    );
  }

  const actionRow =
    showClientSwitcher || action ? (
      <div className="flex flex-wrap items-center justify-end gap-2">
        {showClientSwitcher && <ClientSwitcher className="max-w-[240px]" />}
        {action}
      </div>
    ) : undefined;

  return (
    <div className={cn("space-y-5", className)} data-testid={testId}>
      <PageActionsBar action={actionRow} toolbar={toolbar} />
      <div className={contentClassName}>{children}</div>
    </div>
  );
}
