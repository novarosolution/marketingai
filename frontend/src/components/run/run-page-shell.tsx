"use client";

import { PageHeader } from "@/components/ui/page-shell";
import { EmptyState } from "@/components/ui/empty-state";
import { Btn } from "@/components/ui/btn";
import Link from "next/link";
import { useClient } from "@/contexts/client-context";

type Props = {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  toolbar?: React.ReactNode;
  testId?: string;
  children: React.ReactNode;
  requireClient?: boolean;
};

/** Consistent Run-group page wrapper — operations, billing, and agency settings. */
export function RunPageShell({
  title,
  subtitle,
  action,
  toolbar,
  testId,
  children,
  requireClient = true,
}: Props) {
  const { clientId, client, loading } = useClient();

  if (requireClient && !loading && !clientId) {
    return (
      <EmptyState
        title="No client selected"
        description="Choose a client from the header switcher to manage Run workflows for that account."
        action={
          <Link href="/clients">
            <Btn variant="primary">Manage clients</Btn>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6" data-testid={testId}>
      <PageHeader
        title={title}
        subtitle={
          subtitle ??
          (requireClient && client ? `Operations for ${client.name}` : undefined)
        }
        action={action}
        toolbar={toolbar}
      />
      {children}
    </div>
  );
}
