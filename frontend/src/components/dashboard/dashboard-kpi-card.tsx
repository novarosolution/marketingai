"use client";

import { useEffect, useRef, useState } from "react";
import { motion, useSpring, useTransform } from "framer-motion";
import { cn } from "@/lib/cn";
import { formatDelta } from "@/lib/format";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { Sparkline } from "@/components/ui/sparkline";
import type { TimeseriesPoint } from "@/lib/types";

type DashboardKpiCardProps = {
  label: string;
  value: number;
  format?: (n: number) => string;
  delta?: number | null;
  suffix?: string;
  sparkline?: TimeseriesPoint[];
  sparkColor?: string;
  className?: string;
  index?: number;
  testId?: string;
};

/** Premium KPI card with trend delta and optional sparkline. */
export function DashboardKpiCard({
  label,
  value,
  format = (n) => n.toLocaleString("en-IN"),
  delta,
  suffix = "",
  sparkline,
  sparkColor,
  className,
  index = 0,
  testId,
}: DashboardKpiCardProps) {
  const reducedMotion = useReducedMotion();
  const spring = useSpring(value, {
    stiffness: reducedMotion ? 300 : 90,
    damping: reducedMotion ? 40 : 22,
  });
  const display = useTransform(spring, (v) => format(Math.round(v * 100) / 100) + suffix);
  const prevRef = useRef(value);
  const [flash, setFlash] = useState(false);

  useEffect(() => {
    spring.set(value);
    if (prevRef.current !== value) {
      setFlash(true);
      prevRef.current = value;
      const timer = setTimeout(() => setFlash(false), 700);
      return () => clearTimeout(timer);
    }
  }, [spring, value]);

  const deltaPositive = delta !== null && delta !== undefined && delta >= 0;

  return (
    <motion.div
      initial={reducedMotion ? false : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.35, delay: index * 0.06 }}
      className={cn(
        "glass-card flex flex-col justify-between p-4 sm:p-5 transition-shadow duration-500",
        flash && "ring-2 ring-accent-cyan/40 shadow-glow",
        className
      )}
      aria-label={`${label}: ${format(value)}${suffix}`}
      data-testid={testId}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="type-micro uppercase tracking-wider text-text-muted">{label}</p>
        {delta !== undefined && (
          <span
            className={cn(
              "type-micro font-medium",
              delta === null
                ? "text-text-muted"
                : deltaPositive
                  ? "text-status-green"
                  : "text-status-red"
            )}
          >
            {formatDelta(delta)}
          </span>
        )}
      </div>
      <motion.p
        className="mt-2 font-heading text-2xl font-bold text-text-primary sm:text-3xl"
        animate={flash && !reducedMotion ? { scale: [1, 1.03, 1] } : { scale: 1 }}
        transition={{ duration: 0.35 }}
      >
        {display}
      </motion.p>
      {sparkline && sparkline.length > 0 && (
        <div className="mt-3 opacity-80">
          <Sparkline data={sparkline} color={sparkColor} />
        </div>
      )}
    </motion.div>
  );
}
