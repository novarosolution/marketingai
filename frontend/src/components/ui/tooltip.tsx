"use client";

import { cn } from "@/lib/cn";

type TooltipSide = "top" | "bottom" | "left" | "right";

const SIDE: Record<TooltipSide, string> = {
  top: "bottom-full left-1/2 -translate-x-1/2 mb-2",
  bottom: "top-full left-1/2 -translate-x-1/2 mt-2",
  left: "right-full top-1/2 -translate-y-1/2 mr-2",
  right: "left-full top-1/2 -translate-y-1/2 ml-2",
};

interface TooltipProps {
  content: string;
  children: React.ReactNode;
  side?: TooltipSide;
  className?: string;
}

export function Tooltip({
  content,
  children,
  side = "top",
  className,
}: TooltipProps) {
  return (
    <span className={cn("group/tooltip relative inline-flex", className)}>
      {children}
      <span
        role="tooltip"
        className={cn(
          "pointer-events-none absolute z-toast max-w-[220px] whitespace-normal rounded-card border border-border-hairline bg-navy-raised/95 px-2.5 py-1.5 type-caption text-text-secondary opacity-0 shadow-panel backdrop-blur-sm",
          "transition-opacity duration-fast ease-out",
          "group-hover/tooltip:opacity-100 group-focus-within/tooltip:opacity-100",
          SIDE[side]
        )}
      >
        {content}
      </span>
    </span>
  );
}
