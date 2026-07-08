"use client";

import { AnimatePresence, motion } from "framer-motion";
import { MOTION } from "@/lib/tokens";
import { motionPresets, motionTransition } from "@/lib/motion-presets";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";
import { cn } from "@/lib/cn";

export function StaggerReveal({
  children,
  className,
  stagger = 0.05,
}: {
  children: React.ReactNode;
  className?: string;
  stagger?: number;
}) {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial="hidden"
      animate="visible"
      variants={{
        hidden: {},
        visible: { transition: { staggerChildren: stagger } },
      }}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={cn(className)}
      variants={{
        hidden: { opacity: 0, y: 6 },
        visible: { opacity: 1, y: 0, transition: { duration: MOTION.normal } },
      }}
    >
      {children}
    </motion.div>
  );
}

export function HoverLift({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      whileHover={{ y: -1, transition: { duration: MOTION.fast } }}
      whileTap={{ scale: 0.995, transition: { duration: MOTION.instant } }}
    >
      {children}
    </motion.div>
  );
}

export function ChartReveal({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();
  const preset = motionPresets.fadeUp(reduced);

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial={preset.initial}
      animate={preset.animate}
      transition={motionTransition(reduced, MOTION.slow)}
    >
      {children}
    </motion.div>
  );
}

/** Skeleton → content crossfade. */
export function ContentReveal({
  loading,
  skeleton,
  children,
  className,
}: {
  loading: boolean;
  skeleton: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();

  return (
    <div className={className} aria-busy={loading}>
      <AnimatePresence mode="wait" initial={false}>
        {loading ? (
          <motion.div
            key="skeleton"
            initial={{ opacity: reduced ? 1 : 0.6 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={motionTransition(reduced, MOTION.fast)}
          >
            {skeleton}
          </motion.div>
        ) : (
          <motion.div
            key="content"
            initial={reduced ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={motionTransition(reduced, MOTION.normal)}
          >
            {children}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/** Brief success check — copy, save, approve. */
export function SuccessFlash({
  show,
  className,
  label = "Done",
}: {
  show: boolean;
  className?: string;
  label?: string;
}) {
  const reduced = usePrefersReducedMotion();
  const preset = motionPresets.successPop(reduced);

  return (
    <AnimatePresence>
      {show && (
        <motion.span
          className={cn(
            "inline-flex items-center gap-1 text-status-green type-caption font-medium",
            className
          )}
          initial={preset.initial}
          animate={preset.animate}
          exit={{ opacity: 0, transition: { duration: reduced ? 0.01 : MOTION.fast } }}
          aria-live="polite"
        >
          <span aria-hidden>✓</span>
          {label}
        </motion.span>
      )}
    </AnimatePresence>
  );
}

/** Animated list wrapper — items fade/slide on enter & exit. */
export function AnimatedList({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial="hidden"
      animate="visible"
      variants={{
        hidden: {},
        visible: { transition: { staggerChildren: 0.04, delayChildren: 0.02 } },
      }}
    >
      {children}
    </motion.div>
  );
}

export function AnimatedListItem({
  children,
  className,
  layout = true,
}: {
  children: React.ReactNode;
  className?: string;
  layout?: boolean;
}) {
  const reduced = usePrefersReducedMotion();

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      layout={layout}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -4, transition: { duration: MOTION.fast } }}
      transition={motionTransition(reduced, MOTION.normal)}
    >
      {children}
    </motion.div>
  );
}

/** Tab panel crossfade. */
export function FadeTabPanel({
  active,
  children,
  className,
}: {
  active: boolean;
  children: React.ReactNode;
  className?: string;
}) {
  const reduced = usePrefersReducedMotion();

  if (!active) return null;

  if (reduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={motionTransition(reduced, MOTION.fast)}
    >
      {children}
    </motion.div>
  );
}
