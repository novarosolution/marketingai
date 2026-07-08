"use client";

import { motion } from "framer-motion";
import { cn } from "@/lib/cn";

export function ChatTypingIndicator({ className }: { className?: string }) {
  return (
    <div
      className={cn("flex items-center gap-2 px-1 py-2", className)}
      data-testid="typing-indicator"
      role="status"
      aria-live="polite"
      aria-label="AI is typing"
    >
      <span className="type-caption text-text-muted">Thinking</span>
      <div className="flex gap-1">
        {[0, 1, 2].map((i) => (
          <motion.span
            key={i}
            className="h-1.5 w-1.5 rounded-full bg-accent-cyan"
            animate={{ opacity: [0.25, 1, 0.25], scale: [0.85, 1, 0.85] }}
            transition={{ duration: 1.1, repeat: Infinity, delay: i * 0.18 }}
          />
        ))}
      </div>
    </div>
  );
}
