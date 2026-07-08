"use client";

import { motion } from "framer-motion";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { motionPresets, motionTransition } from "@/lib/motion-presets";
import { MOTION } from "@/lib/tokens";

export function PageTransition({ children }: { children: React.ReactNode }) {
  const reduced = usePrefersReducedMotion();
  const preset = motionPresets.fadeUp(reduced);

  if (reduced) return <>{children}</>;

  return (
    <motion.div
      initial={preset.initial}
      animate={preset.animate}
      transition={motionTransition(reduced, MOTION.normal)}
    >
      {children}
    </motion.div>
  );
}
