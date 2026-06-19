"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AIProposal,
  AssistantCommandResponse,
  Paginated,
} from "@/lib/types";
import { Markdown } from "@/components/ui/markdown";
import { cn } from "@/lib/cn";
import { allNavItems, NAV_SECONDARY } from "@/lib/nav";

type PaletteContextValue = {
  open: boolean;
  setOpen: (open: boolean) => void;
};

const PaletteContext = createContext<PaletteContextValue>({
  open: false,
  setOpen: () => {},
});

export function useCommandPalette() {
  return useContext(PaletteContext);
}

export function CommandPaletteProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <PaletteContext.Provider value={{ open, setOpen }}>
      {children}
      <CommandPaletteDialog open={open} onClose={() => setOpen(false)} />
    </PaletteContext.Provider>
  );
}

function CommandPaletteDialog({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const router = useRouter();
  const { clientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"commands" | "assistant">("commands");
  const [reply, setReply] = useState<string | null>(null);
  const [proposals, setProposals] = useState<AssistantCommandResponse["proposedActions"]>([]);

  const { data: pendingProposals } = useQuery({
    queryKey: ["ai-proposals", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AIProposal>>("/ai/proposals", {
        params: { clientId, status: "pending", pageSize: 5 },
      });
      return data.items;
    },
    enabled: open && !!clientId,
  });

  const ask = useMutation({
    mutationFn: async (message: string) => {
      const { data } = await api.post<AssistantCommandResponse>(
        "/ai/assistant/command",
        { message, clientId: clientId || undefined }
      );
      return data;
    },
    onSuccess: (data) => {
      setReply(data.reply);
      setProposals(data.proposedActions);
      queryClient.invalidateQueries({ queryKey: ["ai-proposals"] });
      if (data.proposedActions.length) {
        toast(
          `${data.proposedActions.length} action(s) awaiting your approval`,
          "success"
        );
      }
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const approve = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/ai/proposals/${id}/approve`, { note: "" });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-proposals"] });
      toast("Approved — review and execute when ready", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const filteredNav = useMemo(() => {
    const q = query.trim().toLowerCase();
    const items = allNavItems();
    if (!q) return items;
    return items.filter((n) => n.label.toLowerCase().includes(q));
  }, [query]);

  const quickPrompts = useMemo(
    () =>
      [
        "Why did leads drop this week?",
        "Create a WhatsApp broadcast for weekend offer",
        "Build a funnel for lead capture",
        "Summarize performance vs last month",
      ].filter((p) => !query || p.toLowerCase().includes(query.toLowerCase())),
    [query]
  );

  const reset = useCallback(() => {
    setQuery("");
    setMode("commands");
    setReply(null);
    setProposals([]);
  }, []);

  useEffect(() => {
    if (!open) reset();
  }, [open, reset]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center bg-black/60 p-4 pt-[12vh] backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl rounded-card-lg border border-border-hairline bg-navy-base shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
      >
        <div className="flex items-center gap-2 border-b border-border-hairline px-4 py-3">
          <svg className="h-4 w-4 text-accent-cyan shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
          </svg>
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && query.trim()) {
                e.preventDefault();
                setMode("assistant");
                ask.mutate(query.trim());
              }
            }}
            placeholder="Ask anything or search… (Enter to ask AI)"
            className="flex-1 bg-transparent text-sm text-text-primary outline-none placeholder:text-text-muted"
          />
          <kbd className="hidden rounded border border-border-hairline px-1.5 py-0.5 text-[10px] text-text-muted sm:inline">
            ⌘K
          </kbd>
        </div>

        <div className="max-h-[50vh] overflow-y-auto p-2">
          {mode === "assistant" && (ask.isPending || reply) && (
            <div className="mb-3 rounded-card border border-accent-royal/30 bg-navy-deep/50 p-3 text-sm">
              {ask.isPending ? (
                <p className="text-text-muted animate-pulse">Thinking…</p>
              ) : (
                <Markdown content={reply || ""} />
              )}
              {proposals.length > 0 && (
                <ul className="mt-3 space-y-1 border-t border-border-hairline pt-2">
                  {proposals.map((p) => (
                    <li
                      key={p._id}
                      className="flex items-center justify-between gap-2 text-xs"
                    >
                      <span>
                        {p.label}{" "}
                        <span className="text-text-muted">({p.risk})</span>
                      </span>
                      <button
                        type="button"
                        className="text-accent-cyan"
                        onClick={() => approve.mutate(p._id)}
                      >
                        Approve
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {pendingProposals && pendingProposals.length > 0 && (
            <div className="mb-2">
              <p className="px-2 py-1 text-[10px] uppercase tracking-wide text-text-muted">
                Pending AI actions
              </p>
              {pendingProposals.map((p) => (
                <button
                  key={p._id}
                  type="button"
                  className="flex w-full items-center justify-between rounded-card px-3 py-2 text-left text-sm hover:bg-navy-deep/60"
                  onClick={() => approve.mutate(p._id)}
                >
                  <span>{p.action.label}</span>
                  <span className="text-[10px] text-status-amber">{p.action.risk}</span>
                </button>
              ))}
            </div>
          )}

          {quickPrompts.length > 0 && (
            <div className="mb-2">
              <p className="px-2 py-1 text-[10px] uppercase tracking-wide text-text-muted">
                Ask AI
              </p>
              {quickPrompts.map((p) => (
                <button
                  key={p}
                  type="button"
                  className={cn(
                    "w-full rounded-card px-3 py-2 text-left text-sm hover:bg-navy-deep/60",
                    ask.isPending && "opacity-50"
                  )}
                  disabled={ask.isPending}
                  onClick={() => {
                    setQuery(p);
                    setMode("assistant");
                    ask.mutate(p);
                  }}
                >
                  {p}
                </button>
              ))}
            </div>
          )}

          <div>
            <p className="px-2 py-1 text-[10px] uppercase tracking-wide text-text-muted">
              Navigate
            </p>
            {filteredNav.map((n) => (
              <button
                key={n.href}
                type="button"
                className="w-full rounded-card px-3 py-2 text-left text-sm hover:bg-navy-deep/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan"
                onClick={() => {
                  router.push(n.href);
                  onClose();
                }}
              >
                {n.label}
                {NAV_SECONDARY.some((s) => s.href === n.href) && (
                  <span className="ml-2 text-[10px] text-text-muted">secondary</span>
                )}
              </button>
            ))}
          </div>
        </div>

        <div className="border-t border-border-hairline px-4 py-2 text-[10px] text-text-muted">
          AI never sends or spends without your explicit approval
        </div>
      </div>
    </div>
  );
}
