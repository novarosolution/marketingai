"use client";

import { moduleIdFromPath, isHintDismissed } from "@/lib/onboarding";
import { MODULE_GUIDES } from "@/lib/module-guides";
import { ModuleHint } from "@/components/onboarding/module-hint";

export function FirstRunShell({
  pathname,
  children,
}: {
  pathname: string;
  children: React.ReactNode;
}) {
  const moduleId = moduleIdFromPath(pathname);
  const guide = moduleId ? MODULE_GUIDES[moduleId] : undefined;
  const showHint = moduleId && guide?.hint && !isHintDismissed(moduleId);

  if (!showHint) return <>{children}</>;

  return (
    <div className="space-y-5">
      <ModuleHint moduleId={moduleId!} text={guide!.hint} />
      {children}
    </div>
  );
}
