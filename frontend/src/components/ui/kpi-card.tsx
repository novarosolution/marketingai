"use client";

import { useEffect, useRef, useState } from "react";
import { motion, useSpring, useTransform } from "framer-motion";
import { cn } from "@/lib/cn";
import { formatDelta } from "@/lib/format";
import { useReducedMotion } from "@/hooks/use-reduced-motion";

interface KpiCardProps {
  label: string;
  value: number;
  format?: (n: number) => string;
  delta?: number | null;
  suffix?: string;
  className?: string;
  index?: number;
}

export function KpiCard({
  label,
  value,
  format = (n) => n.toLocaleString("en-IN"),
  delta,
  suffix = "",
  className,
  index = 0,
}: KpiCardProps) {
  const reducedMotion = useReducedMotion();
  const spring = useSpring(value, {
    stiffness: reducedMotion ? 300 : 90,
    damping: reducedMotion ? 40 : 22,
  });
  const display = useTransform(spring, (v) => format(Math.round(v)) + suffix);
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
      initial={reducedMotion ? false : { opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.45, delay: index * 0.08 }}
      className={cn(
        "glass-card p-5 transition-shadow duration-500",
        flash && "ring-2 ring-accent-cyan/50 shadow-glow",
        className
      )}
      aria-label={`${label}: ${format(value)}${suffix}`}
    >
      <p className="text-xs font-medium uppercase tracking-wider text-text-muted">
        {label}
      </p>
      <motion.p
        className="mt-2 font-heading text-3xl font-bold text-text-primary"
        animate={flash && !reducedMotion ? { scale: [1, 1.04, 1] } : { scale: 1 }}
        transition={{ duration: 0.4 }}
      >
        {display}
      </motion.p>
      {delta !== undefined && (
        <p
          className={cn(
            "mt-1 text-xs font-medium",
            delta === null
              ? "text-text-muted"
              : deltaPositive
                ? "text-status-green"
                : "text-status-red"
          )}
        >
          {formatDelta(delta)} vs prior period
        </p>
      )}
    </motion.div>
  );
}
