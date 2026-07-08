"use client";

import type { ComponentProps } from "react";
import { DomainPageShell } from "@/components/layout/domain-page-shell";

type Props = ComponentProps<typeof DomainPageShell>;

/** AI-group pages — optional inline client switcher beside primary action. */
export function AiPageShell({ showClientSwitcher = true, ...props }: Props) {
  return <DomainPageShell showClientSwitcher={showClientSwitcher} {...props} />;
}
