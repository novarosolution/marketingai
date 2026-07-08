import { MOTION } from "@/lib/tokens";

/** Shared motion presets — always pair with usePrefersReducedMotion(). */
export const motionPresets = {
  /** Page / panel enter */
  fadeUp: (reduced: boolean) =>
    reduced
      ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
      : {
          initial: { opacity: 0, y: 6 },
          animate: { opacity: 1, y: 0 },
          exit: { opacity: 0, y: 4 },
        },

  /** Modal / dialog scale */
  scaleIn: (reduced: boolean) =>
    reduced
      ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
      : {
          initial: { opacity: 0, scale: 0.98, y: 4 },
          animate: { opacity: 1, scale: 1, y: 0 },
          exit: { opacity: 0, scale: 0.98, y: 4 },
        },

  /** Drawer / sheet slide */
  slideFromRight: (reduced: boolean) =>
    reduced
      ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
      : { initial: { x: "100%" }, animate: { x: 0 }, exit: { x: "100%" } },

  slideFromBottom: (reduced: boolean) =>
    reduced
      ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 } }
      : { initial: { y: "100%" }, animate: { y: 0 }, exit: { y: "100%" } },

  /** List item enter */
  listItem: (reduced: boolean) =>
    reduced
      ? {}
      : { initial: { opacity: 0, y: 6 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, height: 0, marginBottom: 0 } },

  /** Success micro-flash */
  successPop: (reduced: boolean) =>
    reduced
      ? { initial: { opacity: 1 }, animate: { opacity: 1 } }
      : { initial: { scale: 0.85, opacity: 0 }, animate: { scale: 1, opacity: 1 } },
} as const;

export function motionTransition(reduced: boolean, duration: number = MOTION.normal) {
  return reduced ? { duration: 0.01 } : { duration, ease: [0.22, 1, 0.36, 1] as const };
}

export function springTransition(reduced: boolean) {
  return reduced ? { duration: 0.01 } : (MOTION.spring as { type: "spring"; stiffness: number; damping: number });
}

export const tapFeedback = (reduced: boolean) =>
  reduced ? undefined : { scale: 0.97, transition: { duration: MOTION.instant } };
