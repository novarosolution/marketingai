"use client";

import { PageHeader } from "@/components/ui/page-shell";
import { EmptyState } from "@/components/ui/empty-state";
import { Btn } from "@/components/ui/btn";
import Link from "next/link";
import { useClient } from "@/contexts/client-context";
import { ClientSwitcher } from "@/components/shell/client-switcher";

type Props = {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  toolbar?: React.ReactNode;
  testId?: string;
  children: React.ReactNode;
  requireClient?: boolean;
  showClientSwitcher?: boolean;
};

/** Consistent AI-group page wrapper — strategist, studio, content planner. */
export function AiPageShell({
  title,
  subtitle,
  action,
  toolbar,
  testId,
  children,
  requireClient = true,
  showClientSwitcher = true,
}: Props) {
  const { clientId, client, loading } = useClient();

  if (requireClient && !loading && !clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Choose a client to use AI features with their brand context."
        action={
          <Link href="/clients">
            <Btn variant="primary">Manage clients</Btn>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-4" data-testid={testId}>
      <PageHeader
        title={title}
        subtitle={subtitle ?? (client ? `AI for ${client.name}` : undefined)}
        action={
          <div className="flex flex-wrap items-center gap-2">
            {showClientSwitcher && <ClientSwitcher className="max-w-[240px]" />}
            {action}
          </div>
        }
        toolbar={toolbar}
      />
      {children}
    </div>
  );
}
