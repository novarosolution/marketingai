"use client";

import { PageHeader } from "@/components/ui/page-shell";
import { usePortalBranding } from "@/contexts/portal-branding-context";

type Props = {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  testId: string;
  children: React.ReactNode;
};

/** Consistent portal page header + spacing (Premium Design Standard). */
export function PortalPageShell({ title, subtitle, action, testId, children }: Props) {
  const branding = usePortalBranding();
  const accent = branding?.primaryColor || branding?.accentColor || "var(--portal-accent)";

  return (
    <div className="space-y-6" data-testid={testId}>
      <PageHeader
        title={title}
        subtitle={subtitle}
        action={action}
        className="[&_h1]:font-heading"
      />
      <div style={{ ["--portal-accent" as string]: accent }}>{children}</div>
    </div>
  );
}
