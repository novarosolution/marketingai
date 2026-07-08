import type { DealStatus, InvoiceStatus, LifecycleStage } from "@/lib/types";
import {
  APPROVAL_STATUS,
  getCampaignStatusDef,
  getDealStatusDef,
  INVOICE_STATUS,
  LEAD_STAGE,
  type ApprovalStatus,
  type StatusDefinition,
} from "@/lib/status-system";
import { Badge } from "@/components/ui/badge";
import { StatusIcon } from "@/components/ui/status-icon";
import { cn } from "@/lib/cn";

export function StatusBadge({
  definition,
  size = "sm",
  className,
  uppercase = true,
}: {
  definition: StatusDefinition;
  size?: "sm" | "md";
  className?: string;
  uppercase?: boolean;
}) {
  return (
    <Badge
      variant={definition.variant}
      size={size}
      dot={definition.dot}
      icon={<StatusIcon name={definition.icon} />}
      className={cn(uppercase && "uppercase", className)}
    >
      {definition.label}
    </Badge>
  );
}

export function LeadStageBadge({
  stage,
  className,
}: {
  stage: LifecycleStage;
  className?: string;
}) {
  return <StatusBadge definition={LEAD_STAGE[stage]} className={className} />;
}

export function DealStatusBadge({
  status,
  rotting,
  className,
}: {
  status: DealStatus;
  rotting?: boolean;
  className?: string;
}) {
  return (
    <StatusBadge
      definition={getDealStatusDef(status, { rotting })}
      uppercase={false}
      className={cn("capitalize", className)}
    />
  );
}

export function InvoiceStatusBadge({
  status,
  className,
}: {
  status: InvoiceStatus;
  className?: string;
}) {
  return <StatusBadge definition={INVOICE_STATUS[status]} className={className} />;
}

export function ApprovalStatusBadge({
  status,
  className,
}: {
  status: ApprovalStatus;
  className?: string;
}) {
  return <StatusBadge definition={APPROVAL_STATUS[status]} className={className} />;
}

export function CampaignStatusBadge({
  status,
  className,
}: {
  status: string;
  className?: string;
}) {
  return (
    <StatusBadge
      definition={getCampaignStatusDef(status)}
      uppercase={false}
      className={cn("capitalize", className)}
    />
  );
}
