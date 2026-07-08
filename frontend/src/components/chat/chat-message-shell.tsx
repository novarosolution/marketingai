"use client";

import { cn } from "@/lib/cn";

export function ChatMessageShell({
  role,
  children,
  className,
}: {
  role: "user" | "assistant";
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "max-w-[min(92%,42rem)] rounded-card-lg px-4 py-3.5 sm:px-5",
        role === "user"
          ? "ml-auto border border-accent-royal/25 bg-accent-royal/10 shadow-glow-sm"
          : "mr-auto border border-border-hairline/80 bg-navy-deep/45 shadow-1",
        className
      )}
      data-testid={role === "user" ? "chat-message-user" : "chat-message-assistant"}
    >
      {children}
    </div>
  );
}

export function ChatStreamingShell({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "mr-auto max-w-[min(92%,42rem)] rounded-card-lg border border-border-hairline/80 bg-navy-deep/45 px-4 py-3.5 shadow-1 sm:px-5",
        className
      )}
      data-testid="chat-streaming"
    >
      {children}
    </div>
  );
}
