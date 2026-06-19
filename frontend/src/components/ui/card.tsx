import { cn } from "@/lib/cn";

type CardVariant = "glass" | "default" | "raised";

const VARIANT: Record<CardVariant, string> = {
  glass: "glass-card",
  default: "surface-card",
  raised: "surface-raised",
};

type CardProps = {
  children: React.ReactNode;
  variant?: CardVariant;
  padding?: "none" | "sm" | "md" | "lg";
  className?: string;
  as?: "div" | "section" | "article";
};

const PADDING: Record<NonNullable<CardProps["padding"]>, string> = {
  none: "",
  sm: "p-3",
  md: "p-5",
  lg: "p-6",
};

/** Base card surface — building block for Panel, KPI cards, etc. */
export function Card({
  children,
  variant = "glass",
  padding = "md",
  className,
  as: Tag = "div",
}: CardProps) {
  return (
    <Tag className={cn("flex flex-col", VARIANT[variant], PADDING[padding], className)}>
      {children}
    </Tag>
  );
}
